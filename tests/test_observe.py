import hashlib
import json
import os
import shutil
import signal
import sys
from pathlib import Path

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.cli import main

ROOT = Path(__file__).resolve().parents[1]
BASE = "base.vcf"
UNSORTED = "defects/VG004-positions-unsorted.vcf"
TOOL = str(Path(__file__).with_name("fake_observe_tool.py").resolve())


def script(mode, *args):
    return [sys.executable, TOOL, mode, *map(str, args)]


def step(mode, *args, stdout=None):
    result = {"args": script(mode, *args)}
    if stdout:
        result["stdout"] = stdout
    return result


def operation(name, steps, output="none", **options):
    fields = {
        "id": name,
        "tool": "fake",
        "version_command": script("version"),
        "output": output,
        **options,
    }
    lines = [
        "[[operation]]",
        *(f"{key} = {json.dumps(value)}" for key, value in fields.items()),
    ]
    for item in steps:
        lines.append("[[operation.steps]]")
        lines.extend(f"{key} = {json.dumps(value)}" for key, value in item.items())
    return "\n".join(lines) + "\n"


def sample_corpus(tmp_path, include_defect=False):
    src = ROOT / "corpus"
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    manifest = json.loads((src / "manifest.json").read_bytes())
    manifest["files"] = [
        row
        for row in manifest["files"]
        if row["defect_id"] is None or (include_defect and row["path"] == UNSORTED)
    ]
    for row in manifest["files"]:
        path = corpus / row["path"]
        path.parent.mkdir(exist_ok=True)
        shutil.copyfile(src / row["path"], path)
    (corpus / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return corpus


def observe(operations, corpus, out, *args):
    return main(
        [
            "observe",
            "--operations",
            str(operations),
            "--corpus",
            str(corpus),
            "--out",
            str(out),
            *map(str, args),
        ]
    )


def observations(out):
    return [
        json.loads(line)
        for line in (out / "observations.jsonl").read_bytes().splitlines()
    ]


def test_vcf_outputs_sort_order_versions_and_provenance(tmp_path):
    corpus = sample_corpus(tmp_path, include_defect=True)
    ops = tmp_path / "operations.toml"
    ops.write_text(
        "".join(
            operation(name, [step(mode, "{input}")], "stdout")
            for name, mode in [
                ("sort", "sort"),
                ("echo", "copy"),
                ("drop", "omit-last"),
            ]
        ),
        encoding="utf-8",
    )
    out = tmp_path / "results"
    assert observe(ops, corpus, out) == 0
    rows = observations(out)
    assert [(row["operation"], row["file"]) for row in rows] == [
        (op, name) for op in ["drop", "echo", "sort"] for name in [BASE, UNSORTED]
    ]
    assert [row["output"] for row in rows] == [
        "differs",
        "differs",
        "equals_input",
        "equals_input",
        "equals_input",
        "equals_base",
    ]
    for row in rows:
        assert row["tool"] == "fake" and row["tool_version"] == "Fake VCF tool 2.1"
        assert (
            row["status"] == "exit0"
            and row["exit_code"] == 0
            and row["failed_step"] is None
        )
        assert row["defect_id"] == (None if row["file"] == BASE else "VG004")
        assert (
            row["input_sha256"]
            == hashlib.sha256((corpus / row["file"]).read_bytes()).hexdigest()
        )
        assert row["stderr_tail"] == row["report_head"] == [] and row["warned"] is False
    assert rows[0]["output_detail"]["record_count"] == 59
    detail = rows[-1]["output_detail"]
    assert detail["record_count"] == 60
    assert (detail["records_vs_input"], detail["records_vs_base"]) == (
        "different",
        "identical",
    )
    assert detail["contigs_vs_input"] and detail["contigs_vs_base"]
    environment = json.loads((out / "environment.json").read_bytes())
    assert environment["harness_version"] == __version__
    assert (
        environment["operations_sha256"] == hashlib.sha256(ops.read_bytes()).hexdigest()
    )
    assert environment["tool_versions"] == {"fake": "Fake VCF tool 2.1"}


def test_steps_reports_normalization_drops_and_warnings(tmp_path):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    steps = [
        step("copy", "{input}", stdout="{workdir}/copied.vcf"),
        step("report", "{input}", "{reference}", "{workdir}/copied.vcf"),
    ]
    ops.write_text(
        operation(
            "report",
            steps,
            report_glob="{workdir}/reports/*.txt",
            drop_lines=["^DROP "],
            warning_pattern="^NOTICE",
        )
        + operation(
            "dropped",
            [step("drop-warning")],
            drop_lines=["^DROP "],
            report_glob="{workdir}/*.report",
        )
        + operation("warn", [step("warn")]),
        encoding="utf-8",
    )
    out = tmp_path / "results"
    assert observe(ops, corpus, out) == 0
    dropped, report, warned = observations(out)
    assert (
        dropped["warned"] is False
        and dropped["stderr_tail"] == []
        and dropped["report_head"] == ["retained"]
    )
    assert report["steps"] == steps
    assert report["output"] == "none" and report["output_detail"] is None
    assert report["stderr_tail"] == ["line two", "path {workdir}", "line four"]
    assert report["report_head"] == ["first", "{workdir}", "third"]
    assert report["warned"] is True and report["failed_step"] is None
    assert warned["warned"] is True and warned["stderr_tail"] == [
        "second",
        "third",
        "fourth",
    ]


def test_nonzero_stops_at_first_failure(tmp_path):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    marker = tmp_path / "should-not-run"
    steps = [step("copy", "{input}"), step("fail"), step("mark", marker)]
    ops.write_text(operation("stops", steps, output="stdout"), encoding="utf-8")
    out = tmp_path / "result"
    assert observe(ops, corpus, out) == 0
    (row,) = observations(out)
    assert (
        row["status"] == "nonzero" and row["exit_code"] == 7 and row["failed_step"] == 2
    )
    assert row["output"] == "none" and row["output_detail"] is None
    assert row["stderr_tail"] == ["failed"] and not marker.exists()


def test_timeout(tmp_path):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    ops.write_text(operation("slow", [step("wait")]), encoding="utf-8")
    out = tmp_path / "result"
    assert observe(ops, corpus, out, "--timeout", "1.5") == 0
    (row,) = observations(out)
    assert (
        row["status"] == "timeout"
        and row["exit_code"] is None
        and row["failed_step"] == 1
    )
    assert row["output"] == "none" and row["output_detail"] is None


@pytest.mark.skipif(os.name == "nt", reason="POSIX subprocess signal exit status")
def test_signal(tmp_path):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    ops.write_text(operation("terminated", [step("signal")]), encoding="utf-8")
    out = tmp_path / "result"
    assert observe(ops, corpus, out) == 0
    (row,) = observations(out)
    assert (
        row["status"] == "signal"
        and row["exit_code"] == -signal.SIGTERM
        and row["failed_step"] == 1
    )
    assert row["output"] == "none" and row["output_detail"] is None


def test_self_check_names_operation_on_volatile_diagnostic(tmp_path, capsys):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    steps = [step("volatile", tmp_path / "persistent-counter")]
    ops.write_text(operation("unstable-diagnostic", steps), encoding="utf-8")
    assert observe(ops, corpus, tmp_path / "first") != 0
    assert "unstable-diagnostic" in capsys.readouterr().err
    ops.write_text(
        operation("unstable-diagnostic", steps, drop_lines=["^run number "]),
        encoding="utf-8",
    )
    assert observe(ops, corpus, tmp_path / "second") == 0


def test_check_detects_changed_observation_and_ignores_package_list(tmp_path):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("echo", [step("copy", "{input}")], "stdout"), encoding="utf-8"
    )
    committed = tmp_path / "committed"
    assert observe(ops, corpus, committed) == 0
    (committed / "conda-packages.txt").write_bytes(
        b"package details from another machine\n"
    )
    assert observe(ops, corpus, tmp_path / "reproduced", "--check", committed) == 0
    (row,) = observations(committed)
    row["warned"] = True
    (committed / "observations.jsonl").write_text(
        json.dumps(row) + "\n", encoding="utf-8"
    )
    assert observe(ops, corpus, tmp_path / "changed", "--check", committed) != 0


def test_self_check_detects_vcf_changes_with_same_output_class(tmp_path, capsys):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    steps = [step("volatile-vcf", tmp_path / "persistent-counter", "{input}")]
    ops.write_text(operation("unstable-record", steps, "stdout"), encoding="utf-8")
    assert observe(ops, corpus, tmp_path / "result") != 0
    assert "unstable-record" in capsys.readouterr().err
