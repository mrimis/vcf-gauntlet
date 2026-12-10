import hashlib
import json
import os
import shlex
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


def operation(name, steps, output="none", *, table="operation", **options):
    fields = {
        "id": name,
        "tool": "fake",
        "version_command": script("version"),
        "output": output,
        **options,
    }
    lines = [
        f"[[{table}]]",
        *(f"{key} = {json.dumps(value)}" for key, value in fields.items()),
    ]
    for item in steps:
        lines.append(f"[[{table}.steps]]")
        lines.extend(f"{key} = {json.dumps(value)}" for key, value in item.items())
    return "\n".join(lines) + "\n"


def sample_corpus(tmp_path, include_defect=False, *, extra_ids=()):
    src = ROOT / "corpus"
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    manifest = json.loads((src / "manifest.json").read_bytes())
    manifest["files"] = [
        row
        for row in manifest["files"]
        if row["defect_id"] is None
        or (include_defect and row["path"] == UNSORTED)
        or row["defect_id"] in extra_ids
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


def test_check_detects_changed_observation_and_ignores_package_lists(tmp_path):
    corpus = sample_corpus(tmp_path)
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("echo", [step("copy", "{input}")], "stdout"), encoding="utf-8"
    )
    committed = tmp_path / "committed"
    assert observe(ops, corpus, committed) == 0
    for name in ("conda-packages.txt", "conda-packages-r.txt"):
        (committed / name).write_bytes(b"package details from another machine\n")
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


def test_vcf_file_output_missing_file_and_first_failed_step(tmp_path):
    corpus = sample_corpus(tmp_path, include_defect=True)
    ops = tmp_path / "operations.toml"
    destination = "{workdir}/recorded.vcf"
    modes = ("clean-file-only", "write-file", "write-file-then-fail")
    ops.write_text(
        "".join(
            operation(
                mode,
                [step(mode, "{input}", destination)],
                "file",
                output_file=destination,
            )
            for mode in modes
        ),
        encoding="utf-8",
    )
    out = tmp_path / "observed"
    assert observe(ops, corpus, out) == 0
    rows = {(r["operation"], r["file"]): r for r in observations(out)}
    for file in (BASE, UNSORTED):
        assert rows["write-file", file]["output"] == "equals_input"
        failed = rows["write-file-then-fail", file]
        assert (failed["status"], failed["output"], failed["output_detail"]) == (
            "nonzero",
            "none",
            None,
        )
    assert rows["clean-file-only", BASE]["output"] == "equals_input"
    missing = rows["clean-file-only", UNSORTED]
    assert (missing["status"], missing["exit_code"], missing["output"]) == (
        "exit0",
        0,
        "differs",
    )
    assert missing["output_detail"]["missing_output"] is True


def test_stderr_pipeline_report_substitutions_versions_and_tools_path(
    tmp_path, monkeypatch
):
    corpus = sample_corpus(tmp_path)
    tools = tmp_path / "custom tools"
    tools.mkdir()
    shutil.copyfile(TOOL, tools / "test.py")
    fake = [sys.executable, "{tools}/test.py"]
    ops = tools / "operations.toml"
    steps = [{"args": [*fake, "filtered-diagnostics"]}]
    ops.write_text(
        operation(
            "filters",
            steps,
            version_command=[*fake, "version-with-wrapper"],
            version_pattern="^test suite",
            keep_lines=[" WARN ", "USER ERROR"],
            drop_lines=["remove-before-rewrite"],
            report_glob="{workdir}/*.report",
            warning_pattern=" WARN ",
            substitutions=[
                [r"^\d\d:\d\d:\d\d\.\d+ ", ""],
                ["remove-before-rewrite", "would survive if substituted first"],
                ["TOKEN", "intermediate"],
                ["intermediate", "stored"],
            ],
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    out = tmp_path / "observed"
    assert observe(ops.relative_to(tmp_path), corpus, out) == 0
    (row,) = observations(out)
    assert row["tool_version"] == "test suite release 2"
    assert row["steps"] == steps
    assert row["stderr_tail"] == ["WARN stored", "USER ERROR details"]
    assert row["warned"] is True
    assert row["report_head"] == ["INFO report stored"]


def test_copy_all_manifest_support_files_under_their_names(tmp_path):
    corpus = sample_corpus(tmp_path)
    manifest_path = corpus / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    extra = "metadata/nested/extra.bin"
    payload = b"\x00\n\r\xff test support\n"
    (corpus / extra).parent.mkdir(parents=True)
    (corpus / extra).write_bytes(payload)
    manifest["files"].append(
        {
            "path": extra,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
            "defect_id": None,
        }
    )
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    support = {
        r["path"]: r["sha256"]
        for r in manifest["files"]
        if r["defect_id"] is None and not r["path"].endswith(".vcf")
    }
    assert {"reference.dict", "samples.psam", extra} <= support.keys()
    probe_args = [arg for name, digest in support.items() for arg in (name, digest)]
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("copy-support", [step("probe-support", *probe_args)]),
        encoding="utf-8",
    )
    out = tmp_path / "observed"
    assert observe(ops, corpus, out) == 0
    (row,) = observations(out)
    assert row["status"] == "exit0"


def test_annotation_and_reordering_against_actual_clean_output(tmp_path):
    corpus = sample_corpus(tmp_path, include_defect=True)
    ops = tmp_path / "operations.toml"
    modes = ("annotate", "sort-and-annotate", "sort-and-tag-origin")
    ops.write_text(
        "".join(operation(mode, [step(mode, "{input}")], "stdout") for mode in modes),
        encoding="utf-8",
    )
    out = tmp_path / "observed"
    assert observe(ops, corpus, out) == 0
    rows = {(r["operation"], r["file"]): r for r in observations(out)}
    for mode in modes:
        clean = rows[mode, BASE]
        assert clean["output"] == "core_input"
        assert clean["output_detail"]["records_vs_input"] == "core"
        assert clean["output_detail"]["contigs_vs_input"] is False
        assert clean["output_detail"]["records_vs_clean_run"] is None
        assert clean["output_detail"]["contigs_vs_clean_run"] is None
    assert rows["annotate", UNSORTED]["output"] == "core_input"
    same = rows["sort-and-annotate", UNSORTED]
    assert same["output"] == "equals_clean_run"
    assert same["output_detail"]["records_vs_input"] == "different"
    assert same["output_detail"]["records_vs_base"] == "core"
    assert same["output_detail"]["records_vs_clean_run"] == "identical"
    assert same["output_detail"]["contigs_vs_clean_run"] is True
    core = rows["sort-and-tag-origin", UNSORTED]
    assert core["output"] == "core_base"
    assert core["output_detail"]["records_vs_clean_run"] == "core"


def test_clean_output_chrom_diagnostic_uses_records_in_first_seen_order(
    tmp_path, capsys
):
    corpus = sample_corpus(tmp_path, include_defect=True)
    output_vcf = tmp_path / "fake-output.vcf"
    output_vcf.write_bytes(
        b"##fileformat=VCFv4.2\n##contig=<ID=unused,length=10>\n"
        b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
        b"Z\t1\t.\tA\tC\t.\tPASS\t.\n"
        b"Z\t2\t.\tA\tC\t.\tPASS\t.\n"
        b"A\t1\t.\tA\tC\t.\tPASS\t.\n"
    )
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("export", [step("copy", output_vcf)], "stdout"), encoding="utf-8"
    )
    plain, gated = tmp_path / "plain", tmp_path / "gated"
    assert observe(ops, corpus, plain) == 0
    assert "clean output CHROM" not in capsys.readouterr().out
    assert observe(ops, corpus, gated, "--require-clean-exit0") == 0
    diagnostics = [
        line
        for line in capsys.readouterr().out.splitlines()
        if "clean output CHROM" in line
    ]
    assert diagnostics == ['export clean output CHROM = ["Z", "A"]']
    assert (gated / "observations.jsonl").read_bytes() == (
        plain / "observations.jsonl"
    ).read_bytes()


def test_require_clean_exit0_accepts_defect_failure_and_reports_clean_failure(
    tmp_path, capsys
):
    corpus = sample_corpus(tmp_path, include_defect=True)
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("unsorted", [step("fail-on-unsorted", "{input}")]), encoding="utf-8"
    )
    good = tmp_path / "clean-ok"
    assert observe(ops, corpus, good, "--require-clean-exit0") == 0
    assert [r["status"] for r in observations(good)] == ["exit0", "nonzero"]
    ops.write_text(operation("bad-clean", [step("fail")]), encoding="utf-8")
    out = tmp_path / "clean-failed"
    assert observe(ops, corpus, out, "--require-clean-exit0") != 0
    assert "bad-clean" in capsys.readouterr().err
    assert observations(out)[0]["exit_code"] == 7


def test_hosted_job_records_once_then_compares_fresh_files(tmp_path, monkeypatch):
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    steps = workflow.split("\n      - ")
    (run_step,) = [s for s in steps if "vcf-gauntlet observe " in s]
    (compare_step,) = [s for s in steps if 'cmp "$RUNNER_TEMP/observed/' in s]
    assert steps.index(run_step) < steps.index(compare_step)
    assert workflow.count("vcf-gauntlet observe ") == 1
    assert {
        tuple(shlex.split(line.strip()))
        for line in compare_step.splitlines()
        if line.strip().startswith("cmp ")
    } == {
        ("cmp", f"$RUNNER_TEMP/observed/{name}", f"results/{name}")
        for name in ("observations.jsonl", "environment.json", "repairs.jsonl")
    }

    # Both definitions run twice per selected file during one invocation.
    sample_corpus(tmp_path, include_defect=True)
    tools = tmp_path / "tools"
    tools.mkdir()
    counter = tmp_path / "counter"
    r_prefix = tmp_path / "R environment"
    (r_prefix / "bin").mkdir(parents=True)
    (tools / "operations.toml").write_text(
        operation(
            "count",
            [step("volatile", counter)],
            env="r",
            drop_lines=["^run number "],
        ),
        encoding="utf-8",
    )
    repair_counter = tmp_path / "repair-counter"
    (tools / "repairs.toml").write_text(
        operation(
            "count-repair",
            [step("volatile", repair_counter)],
            table="repair",
            title="Count runs",
            defects=["VG004"],
            drop_lines=["^run number "],
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    (command,) = [
        line.strip()
        for line in run_step.splitlines()
        if "vcf-gauntlet observe " in line
    ]
    executable, *args = shlex.split(command)
    assert (
        executable == "vcf-gauntlet"
        and "--require-clean-exit0" in args
        and "--check" not in args
    )
    assert args[args.index("--env") + 1] == "r=$r_prefix"
    assert (
        main(
            [
                arg.replace("$RUNNER_TEMP", str(tmp_path)).replace(
                    "$r_prefix", str(r_prefix)
                )
                for arg in args
            ]
        )
        == 0
    )
    assert (
        counter.read_text(encoding="utf-8")
        == repair_counter.read_text(encoding="utf-8")
        == "4"
    )
    assert {p.name for p in (tmp_path / "observed").iterdir()} == {
        "observations.jsonl",
        "environment.json",
        "repairs.jsonl",
    }


def test_repair_rows_and_unchanged_observations(tmp_path):
    corpus = sample_corpus(tmp_path, include_defect=True, extra_ids=["VG005"])
    base = (corpus / BASE).read_bytes()
    contents = {
        "identical": base,
        "equivalent": base.replace(b"\t0/1\t", b"\t1/0\t", 1),
        "metadata": b"##extra=stand-in\n" + base,
        "core-only": base.replace(b"\t.\t", b"\tnew-id\t", 1),
        "contigs": base.replace(b"##contig=<ID=chr1,", b"##contig=<ID=renamed,", 1),
        "newline": base.removesuffix(b"\n"),
        "empty": b"",
    }
    assert all(data != base for name, data in contents.items() if name != "identical")
    plans = []
    for name, data in contents.items():
        path = tmp_path / (name + ".vcf")
        path.write_bytes(data)
        plans.append(
            operation(
                name,
                [step("copy", path)],
                "stdout",
                table="repair",
                tool="repair stand-in",
                title=name,
                defects=["VG004"],
            )
        )
    for name, options in (
        ("no-output", {}),
        ("missing-file", {"output": "file", "output_file": "{workdir}/absent.vcf"}),
        ("failed", {"output": "stdout"}),
    ):
        mode = "fail" if name == "failed" else "warn"
        plans.append(
            operation(
                name,
                [step(mode)],
                table="repair",
                title=name,
                defects=["VG004"],
                tool="repair stand-in",
                **options,
            )
        )
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("regular", [step("copy", "{input}")], "stdout"), encoding="utf-8"
    )
    repairs = tmp_path / "repairs.toml"
    repairs.write_text("".join(plans), encoding="utf-8")
    combined, original = tmp_path / "combined", tmp_path / "original"
    assert observe(ops, corpus, combined, "--repairs", repairs) == 0
    assert observe(ops, corpus, original) == 0
    assert {f.name for f in original.iterdir()} == {
        "observations.jsonl",
        "environment.json",
    }
    assert (combined / "observations.jsonl").read_bytes() == (
        original / "observations.jsonl"
    ).read_bytes()
    expected_environment = {
        "harness_version": __version__,
        "operations_sha256": hashlib.sha256(ops.read_bytes()).hexdigest(),
        "tool_versions": {"fake": "Fake VCF tool 2.1"},
    }
    assert (original / "environment.json").read_bytes() == (
        json.dumps(expected_environment, indent=2, sort_keys=True) + "\n"
    ).encode()
    assert json.loads((combined / "environment.json").read_bytes()) == {
        **expected_environment,
        "repairs_sha256": hashlib.sha256(repairs.read_bytes()).hexdigest(),
        "repair_tool_versions": {"repair stand-in": "Fake VCF tool 2.1"},
    }
    rows = [
        json.loads(line)
        for line in (combined / "repairs.jsonl").read_bytes().splitlines()
    ]
    names = sorted([*contents, "no-output", "missing-file", "failed"])
    assert [(r["repair"], r["file"]) for r in rows] == [
        (name, file) for name in names for file in (BASE, UNSORTED)
    ]
    for row in rows:
        assert list(row) == [
            "repair",
            "title",
            "tool",
            "tool_version",
            "file",
            "defect_id",
            "input_sha256",
            "steps",
            "status",
            "exit_code",
            "failed_step",
            "output_detail",
            "equals_base",
            "stderr_tail",
        ]
        name, detail = row["repair"], row["output_detail"]
        assert row["title"] == name and row["tool"] == "repair stand-in"
        assert row["tool_version"] == "Fake VCF tool 2.1"
        assert (
            row["input_sha256"]
            == hashlib.sha256((corpus / row["file"]).read_bytes()).hexdigest()
        )
        assert row["defect_id"] == (None if row["file"] == BASE else "VG004")
        assert row["equals_base"] is (name in {"identical", "equivalent", "metadata"})
        if name == "failed":
            assert (
                row["status"],
                row["exit_code"],
                row["failed_step"],
                row["stderr_tail"],
            ) == ("nonzero", 7, 1, ["failed"])
        if name in {"empty", "no-output", "missing-file", "failed"}:
            assert detail is None
        else:
            assert list(detail) == [
                "record_count",
                "records_vs_base",
                "contigs_vs_base",
                "final_newline",
                "identical_to_base",
            ]
            assert detail == {
                "record_count": 60,
                "records_vs_base": {
                    "core-only": "different",
                    "equivalent": "equivalent",
                }.get(name, "identical"),
                "contigs_vs_base": name != "contigs",
                "final_newline": name != "newline",
                "identical_to_base": name == "identical",
            }


def test_repair_rerun_and_clean_gate_and_baseline(tmp_path, capsys):
    corpus = sample_corpus(tmp_path, include_defect=True)
    ops, repairs = tmp_path / "ops.toml", tmp_path / "repairs.toml"
    ops.write_text(operation("regular", [step("warn")]), encoding="utf-8")

    def plan(steps):
        repairs.write_text(
            operation(
                "repair-one",
                steps,
                table="repair",
                title="Repair one",
                defects=["VG004"],
            ),
            encoding="utf-8",
        )

    baseline, fresh = tmp_path / "baseline", tmp_path / "fresh"
    plan([step("volatile", tmp_path / "counter")])
    assert observe(ops, corpus, fresh, "--repairs", repairs) != 0
    assert "self-check failed for stderr_tail" in capsys.readouterr().err
    assert not fresh.exists()
    plan([step("fail")])
    assert (
        observe(ops, corpus, baseline, "--repairs", repairs, "--require-clean-exit0")
        != 0
    )
    assert "repair-one: nonzero" in capsys.readouterr().err
    assert observe(ops, corpus, fresh, "--repairs", repairs, "--check", baseline) == 0
    (baseline / "repairs.jsonl").write_bytes(b"other\n")
    assert observe(ops, corpus, fresh, "--repairs", repairs, "--check", baseline) != 0
    assert "repairs.jsonl differs from baseline" in capsys.readouterr().err
