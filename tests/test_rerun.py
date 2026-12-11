import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import pytest
from test_observe import (
    BASE,
    UNSORTED,
    observations,
    observe,
    operation,
    sample_corpus,
    script,
    step,
)

from vcf_gauntlet import CITATION_URL, __version__, cli
from vcf_gauntlet.rerun import _same_output

TITLE = "Two neighbouring records out of order"
SITE = "https://mrimis.github.io/vcf-gauntlet/"
LIMITS = (
    "Limits: each command ran once, on the small test files of the corpus. "
    "Another result does not say which of the two results is right. "
    "The record was made on Linux. Your own files may behave differently."
)
RESULT_FIELDS = "status exit_code failed_step output output_detail warned stderr_tail report_head".split()


def definition(name="read", tool="fake", steps=None, **options):
    if steps is None:
        steps = [step("rerun-step", name, "{input}")]
    return operation(
        name,
        steps,
        "stdout",
        tool=tool,
        version_command=script("rerun-version", tool),
        **options,
    )


class SmallRecord:
    def __init__(self, directory, monkeypatch, capsys, *, extra_ids=()):
        self.directory = directory
        self.corpus = sample_corpus(directory, include_defect=True, extra_ids=extra_ids)
        self.operations = directory / "operations.toml"
        self.recorded = directory / "recorded"
        self.settings = directory / "settings.json"
        self.calls = directory / "calls.txt"
        self.capsys = capsys
        self.builds = []
        monkeypatch.setenv("FAKE_VCF_SETTINGS", str(self.settings))
        monkeypatch.setenv("FAKE_VCF_CALLS", str(self.calls))
        monkeypatch.setattr(cli, "bundled_tools_directory", lambda: directory)
        monkeypatch.setattr(cli, "build_corpus", self.build)

    def build(self, directory):
        self.builds.append(directory)
        shutil.copytree(self.corpus, directory, dirs_exist_ok=True)
        return (
            len(json.loads((self.corpus / "manifest.json").read_bytes())["files"]) + 1
        )

    def record(self, definitions=None, settings=None, *observe_args):
        self.operations.write_text(definitions or definition(), encoding="utf-8")
        self.settings.write_text(json.dumps(settings or {}), encoding="utf-8")
        assert observe(self.operations, self.corpus, self.recorded, *observe_args) == 0
        self.capsys.readouterr()
        self.calls.unlink()

    def rerun(self, settings=None, *options):
        self.settings.write_text(json.dumps(settings or {}), encoding="utf-8")
        target = self.directory / "report.json"
        target.unlink(missing_ok=True)
        status = cli.main(
            ["rerun", "--recorded", str(self.recorded), "--json", str(target), *options]
        )
        stdout, stderr = self.capsys.readouterr()
        report = json.loads(target.read_bytes()) if target.exists() else None
        assert all(not path.exists() for path in self.builds)
        return status, stdout, stderr, report

    def log(self):
        return (
            self.calls.read_text(encoding="utf-8").splitlines()
            if self.calls.exists()
            else []
        )


@pytest.fixture
def sample(tmp_path, monkeypatch, capsys):
    return SmallRecord(tmp_path, monkeypatch, capsys)


def test_recorded_result_and_json_fields(sample):
    sample.record()
    status, out, err, report = sample.rerun()
    assert status == 0
    assert err == "read: 2 runs with fake version 1\n"
    assert list(report) == (
        "tool version command test_files asked table_tools runs other_result tools not_run results citation".split()
    )
    assert list(report.values())[:8] == [
        "vcf-gauntlet",
        __version__,
        "rerun",
        2,
        None,
        1,
        2,
        0,
    ]
    assert report["not_run"] == []
    assert report["tools"] == [
        {
            "tool": "fake",
            "version": "fake version 1",
            "recorded_version": "fake version 1",
            "runs": 2,
            "recorded_result": 2,
            "other_result": 0,
            "other_output": 0,
            "other_messages": 0,
        }
    ]
    assert [row["file"] for row in report["results"]] == [BASE, UNSORTED]
    for row, original in zip(
        report["results"], observations(sample.recorded), strict=True
    ):
        assert list(row) == (
            "operation tool file defect_id title commands input_records same_result same_output same_messages recorded yours url".split()
        )
        assert row["operation"] == "read" and row["tool"] == "fake"
        assert row["title"] == (TITLE if row["defect_id"] else None)
        assert (
            row["url"]
            == SITE
            + ("defects/VG004.html" if row["defect_id"] else "base.html")
            + "#read"
        )
        assert row["input_records"] == 60
        assert row["same_result"] and row["same_output"] and row["same_messages"]
        assert list(row["recorded"]) == list(row["yours"]) == RESULT_FIELDS
        assert (
            row["recorded"]
            == row["yours"]
            == {key: original[key] for key in RESULT_FIELDS}
        )
    assert out.splitlines() == [
        f"vcf-gauntlet rerun, version {__version__}",
        "Test files: 2 (the clean file and 1 defect file)",
        "Tools found: 1 of 1",
        "",
        "RESULT: all 2 runs gave the recorded result.",
        "",
        "TOOLS",
        "fake",
        "  Yours: fake version 1 (the recorded version)",
        "  2 runs: 2 with the recorded result, 0 with another result.",
        "",
        "Cite: " + report["citation"]["cite"],
        "For a methods section: " + report["citation"]["methods"],
        LIMITS,
    ]
    assert report["citation"]["methods"] == (
        f"The recorded commands of vcf-gauntlet {__version__} ({CITATION_URL}) were run again "
        "with fake version 1 on its 2 test files. 2 of 2 runs gave the recorded result."
    )


def test_version_change(sample):
    sample.record()
    status, out, err, report = sample.rerun(
        {"version:fake": {"version": "\n  fake version 2  \nextra line"}}
    )
    assert status == 0 and report["other_result"] == 0
    assert "  Yours: fake version 2\n  Recorded: fake version 1\n" in out
    assert report["tools"][0]["version"] == "fake version 2"
    assert report["tools"][0]["recorded_version"] == "fake version 1"
    assert err == "read: 2 runs with fake version 2\n"


def test_changed_exit_from_success_and_quoted_command(sample):
    args = script("rerun-step", "read", "{input}", "two words", "user's")
    sample.record(definition(steps=[{"args": args}]))
    line = "sample's retained text\twith a tab"
    status, out, _, report = sample.rerun({"read:VG004": {"exit": 3, "stderr": line}})
    assert status == 1 and report["other_result"] == 1
    assert "RESULT: 1 of 2 runs gave another result than the record." in out
    changed = report["results"][1]
    assert not changed["same_result"] and changed["yours"]["exit_code"] == 3
    assert changed["recorded"]["exit_code"] == 0 and changed["yours"][
        "stderr_tail"
    ] == [line]
    entry = out.split("ANOTHER RESULT (1)\n", 1)[1].split("\n\n", 1)[0].splitlines()
    assert entry[0] == f"read on VG004 {TITLE}"
    assert entry[1].startswith("  Command: ")
    command = entry[1].removeprefix("  Command: ")
    assert changed["commands"] == [command] and shlex.split(command, posix=True) == args
    assert entry[2:] == [
        "  Recorded: Finished, same as the file it was given. Records: 60 in the input, 60 in the output",
        "  Yours: Stopped with an error (exit code 3)",
        "  Last lines of your run:",
        "    " + line,
        "  More: " + SITE + "defects/VG004.html#read",
    ]
    assert "SAME RESULT, OTHER MESSAGES" not in out


def test_changed_nonzero_exit_code(sample):
    sample.record(settings={"read:base": {"exit": 3}})
    status, out, _, report = sample.rerun({"read:base": {"exit": 4}})
    assert status == 1 and report["other_result"] == 1
    assert "read on the clean file\n" in out
    assert (
        "  Recorded: Stopped with an error (exit code 3)\n  Yours: Stopped with an error (exit code 4)\n"
        in out
    )
    assert "Last lines of your run:" not in out
    changed = report["results"][0]
    assert [changed[k]["exit_code"] for k in ("recorded", "yours")] == [3, 4]
    assert changed["url"] == SITE + "base.html#read"


def test_changed_failed_step_and_redirect(sample):
    path = "{workdir}/copied file.vcf"
    first, second = (
        step("rerun-step", "first", "{input}", stdout=path),
        step("rerun-step", "second", path),
    )
    sample.record(definition(steps=[first, second]), {"first:VG004": {"exit": 3}})
    status, out, _, report = sample.rerun({"second:VG004": {"exit": 3}})
    assert status == 1 and report["other_result"] == 1
    changed = report["results"][1]
    assert [changed[k]["failed_step"] for k in ("recorded", "yours")] == [1, 2]
    assert (
        "  Recorded: Stopped with an error (exit code 3, step 1 of 2)\n  Yours: Stopped with an error (exit code 3, step 2 of 2)"
        in out
    )
    commands = changed["commands"]
    assert [shlex.split(c) for c in commands] == [
        [*first["args"], ">", path],
        second["args"],
    ]
    assert [
        line.removeprefix("  Command: ")
        for line in out.splitlines()
        if line.startswith("  Command: ")
    ] == commands


def both_files(mode, **settings):
    return {f"read:{case}": {"mode": mode, **settings} for case in ("base", "VG004")}


def test_output_class_uses_this_runs_clean_output(sample):
    sample.record(settings=both_files("omit-last"))
    status, out, _, report = sample.rerun(both_files("sort-and-annotate"))
    assert status == 1 and report["other_result"] == 2
    changed = report["results"][1]
    assert [changed[k]["output"] for k in ("recorded", "yours")] == [
        "differs",
        "equals_clean_run",
    ]
    assert (
        "  Recorded: Finished, other output (differs). Records: 60 in the input, 59 in the output"
        in out
    )
    assert (
        "  Yours: Finished, other output (as clean run). Records: 60 in the input, 60 in the output"
        in out
    )
    assert changed["yours"]["output_detail"]["record_count"] == 60


@pytest.mark.parametrize(
    ("old", "new", "same"),
    [
        (None, None, True),
        (None, {"missing_output": True}, False),
        ({"missing_output": True}, {"missing_output": True}, True),
        ({"missing_output": True}, {"comparison_sha256": "a" * 64}, False),
        (None, {"comparison_sha256": "a" * 64}, False),
    ],
)
def test_absent_and_missing_outputs(old, new, same):
    assert _same_output(old, new) is same
    assert _same_output(new, old) is same


def test_changed_clean_run_leaves_unchanged_defect_output_out_of_other_output(
    tmp_path, monkeypatch, capsys
):
    sample = SmallRecord(tmp_path, monkeypatch, capsys, extra_ids=("VG011",))
    sample.record()
    status, out, _, report = sample.rerun({"read:base": {"mode": "omit-last"}})
    base, _, header_only = report["results"]
    assert status == 1 and not base["same_result"]
    assert header_only["defect_id"] == "VG011"
    old = header_only["recorded"]["output_detail"]
    new = header_only["yours"]["output_detail"]
    assert old["records_vs_clean_run"] == "identical"
    assert new["records_vs_clean_run"] == "different"
    assert header_only["same_result"] and header_only["same_output"]
    assert header_only["same_messages"]
    assert (
        report["tools"][0]["other_output"] == report["tools"][0]["other_messages"] == 0
    )
    assert "SAME RESULT, OTHER OUTPUT" not in out


def test_other_output_with_same_class_and_same_number_of_records(sample):
    sample.record(settings=both_files("omit-last"))
    status, out, _, report = sample.rerun(both_files("omit-first"))
    assert status == 0 and report["other_result"] == 0
    for row in report["results"]:
        assert row["same_result"] and not row["same_output"] and row["same_messages"]
        assert row["recorded"]["output"] == row["yours"]["output"] == "differs"
        assert (
            row["recorded"]["output_detail"]["record_count"]
            == row["yours"]["output_detail"]["record_count"]
            == 59
        )
    assert "  Of the 2: 2 wrote other output, 0 printed other messages." in out
    assert (
        "SAME RESULT, OTHER OUTPUT (2)\n"
        "  The records or the ##contig lines of these outputs differ from the recorded outputs.\n"
        "  read: the clean file, VG004\n" in out
    )
    assert report["tools"][0]["other_output"] == 2


@pytest.mark.parametrize(
    ("old", "new", "key", "expected_old", "expected_new"),
    [
        (
            {"stderr": "before"},
            {"stderr": "after"},
            "stderr_tail",
            ["before"],
            ["after"],
        ),
        (
            {"report": "before"},
            {"report": "after"},
            "report_head",
            ["before"],
            ["after"],
        ),
        (
            {"stderr": "warning\none\ntwo\nthree"},
            {"stderr": "notice\none\ntwo\nthree"},
            "warned",
            True,
            False,
        ),
    ],
)
def test_other_messages(sample, old, new, key, expected_old, expected_new):
    sample.record(definition(report_glob="*.report"), {"read:VG004": old})
    status, out, _, report = sample.rerun({"read:VG004": new})
    assert status == 0 and report["other_result"] == 0
    assert (
        "SAME RESULT, OTHER MESSAGES (1)\n  The JSON report lists the recorded lines and your lines for every run. Write it with --json."
        in out
    )
    assert report["tools"][0]["other_messages"] == 1
    row = report["results"][1]
    assert row["same_result"] and row["same_output"] and not row["same_messages"]
    assert [row[k][key] for k in ("recorded", "yours")] == [expected_old, expected_new]


def test_one_run_can_count_for_both_kinds_of_change(sample):
    sample.record(settings=both_files("omit-last"))
    settings = both_files("omit-last")
    settings["read:VG004"] = {"mode": "omit-first", "stderr": "changed message"}
    status, out, _, report = sample.rerun(settings)
    assert (
        status == 0
        and "Of the 2: 1 wrote other output, 1 printed other messages." in out
    )
    assert (
        "SAME RESULT, OTHER OUTPUT (1)" in out
        and "SAME RESULT, OTHER MESSAGES (1)" in out
    )
    assert (
        report["tools"][0]["other_output"] == report["tools"][0]["other_messages"] == 1
    )


def test_step_timeout(sample):
    sample.record()
    status, out, _, report = sample.rerun(
        {"read:VG004": {"mode": "wait"}}, "--timeout", "1.5"
    )
    assert status == 1 and report["other_result"] == 1
    row = report["results"][1]
    assert row["yours"]["status"] == "timeout" and row["yours"]["exit_code"] is None
    assert (
        row["yours"]["failed_step"] == 1
        and "  Yours: Did not finish within the time limit\n" in out
    )


@pytest.mark.parametrize(
    ("settings", "detail"),
    [
        ({"version": "some error", "exit": 4}, "ended with status 4"),
        ({"version": "  "}, "printed no version"),
    ],
)
def test_unavailable_version_skips_commands(sample, settings, detail):
    sample.record()
    status, out, err, report = sample.rerun({"version:fake": settings})
    reason = (
        f"The program {sys.executable} is on PATH, but the version command {detail}."
    )
    assert status == 2 and err == ""
    assert "RESULT: no command was run." in out and "For a methods section:" not in out
    assert "NOT RUN (1)\n  fake: " + reason in out
    assert report["not_run"] == [{"tool": "fake", "reason": reason}]
    assert (
        report["citation"]["methods"] is None
        and report["runs"] == 0
        and report["results"] == []
    )
    assert sample.log() == ["version:fake"]


def test_path_executable_is_used_for_the_version_and_each_step(sample, monkeypatch):
    interpreter = Path(sys.executable)
    name = interpreter.name
    commands = definition().replace(json.dumps(sys.executable), json.dumps(name))
    monkeypatch.setenv(
        "PATH", str(interpreter.parent) + os.pathsep + os.environ["PATH"]
    )
    sample.record(commands)

    monkeypatch.chdir(interpreter.parent.parent)
    monkeypatch.setenv(
        "PATH", interpreter.parent.name + os.pathsep + os.environ["PATH"]
    )
    launched = []
    run = subprocess.run

    def track(args, **kwargs):
        launched.append((args[0], kwargs.get("executable")))
        return run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", track)
    status, _, _, report = sample.rerun()
    assert status == 0 and report["runs"] == 2
    selected = str(Path(shutil.which(name)).absolute())
    assert Path(selected).samefile(interpreter)
    assert launched == [(name, selected)] * 3
    assert sample.log() == ["version:fake", "read:base", "read:VG004"]


def test_missing_step_program_skips_even_the_version_command(sample, monkeypatch):
    executable = Path(sys.executable)
    name = executable.name
    monkeypatch.setenv("PATH", str(executable.parent) + os.pathsep + os.environ["PATH"])
    secondary = step("rerun-step", "second", "{input}")
    secondary["args"][0] = name
    sample.record(definition(steps=[step("rerun-step", "first", "{input}"), secondary]))
    monkeypatch.setenv("PATH", str(sample.directory / "empty-path"))
    status, out, err, report = sample.rerun()
    reason = f"The program {name} is not on PATH."
    assert status == 2 and err == ""
    assert "Tools found: 0 of 1" in out and "NOT RUN (1)\n  fake: " + reason in out
    assert report["not_run"] == [{"tool": "fake", "reason": reason}]
    assert report["tools"] == [] and sample.log() == []


@pytest.mark.parametrize("failure", ["start", "timeout"])
def test_version_probe_start_and_timeout(sample, monkeypatch, failure):
    sample.record()

    def reject(args, **kwargs):
        assert "rerun-version" in args and kwargs["timeout"] == 60
        if failure == "start":
            raise OSError("simulated failure")
        raise subprocess.TimeoutExpired(args, 60)

    monkeypatch.setattr(subprocess, "run", reject)
    status, out, err, report = sample.rerun()
    expected = (
        f"The program {sys.executable} could not be started."
        if failure == "start"
        else f"The program {sys.executable} is on PATH, but the version command did not finish in 60 seconds."
    )
    assert status == 2 and err == "" and "NOT RUN (1)\n  fake: " + expected in out
    assert report["not_run"] == [{"tool": "fake", "reason": expected}]
    assert sample.log() == []


@pytest.mark.parametrize(
    ("requested", "tool_names", "joined"),
    [
        (["beta", "beta"], ["beta"], "beta version 1"),
        (
            ["beta", "alpha", "beta"],
            ["alpha", "beta"],
            "alpha version 1 and beta version 1",
        ),
        (
            [],
            ["alpha", "beta", "gamma"],
            "alpha version 1, beta version 1 and gamma version 1",
        ),
    ],
)
def test_tool_selection_order_and_methods(sample, requested, tool_names, joined):
    sample.record(
        "".join(definition(name, name) for name in ("gamma", "beta", "alpha"))
    )
    options = [arg for name in requested for arg in ("--tool", name)]
    status, out, err, report = sample.rerun(None, *options)
    assert status == 0 and report["other_result"] == 0
    assert report["asked"] == (list(dict.fromkeys(requested)) if requested else None)
    assert [entry["tool"] for entry in report["tools"]] == tool_names
    assert report["not_run"] == [] and "\nNOT RUN" not in out
    assert report["table_tools"] == 3
    count = len(tool_names)
    assert (
        f"Tools found: {count} of {count}"
        + (" named with --tool" if requested else "")
        + "\n"
        in out
    )
    assert err.splitlines() == [
        f"{name}: 2 runs with {name} version 1" for name in tool_names
    ]
    assert [row["tool"] for row in report["results"]] == [
        name for name in tool_names for _ in range(2)
    ]
    assert (
        f"with {joined} on its 2 test files. {2 * count} of {2 * count} runs gave the recorded result."
        in report["citation"]["methods"]
    )
    assert "For a methods section: " + report["citation"]["methods"] in out


def test_tool_probe_and_each_step_run_once_in_order(sample):
    first = step("rerun-step", "first", "{input}")
    second = step("rerun-step", "second", "{input}")
    sample.record(definition("z-last") + definition("a-first", steps=[first, second]))
    status, out, err, report = sample.rerun()
    assert (
        status == 0
        and report["runs"] == 4
        and "RESULT: all 4 runs gave the recorded result." in out
    )
    assert sample.log() == [
        "version:fake",
        "first:base",
        "second:base",
        "first:VG004",
        "second:VG004",
        "z-last:base",
        "z-last:VG004",
    ]
    assert err.splitlines() == [
        "a-first: 2 runs with fake version 1",
        "z-last: 2 runs with fake version 1",
    ]


def test_unknown_tool_runs_nothing(sample):
    sample.record(definition(tool="bb") + definition("another", tool="aa"))
    status, out, err, report = sample.rerun(None, "--tool", "bb", "--tool", "Aa")
    assert status == 2 and report is None and out == ""
    assert (
        err == "vcf-gauntlet: Unknown tool: Aa. The tools of the table are: aa, bb.\n"
    )
    assert sample.log() == []


def test_changed_operations_runs_nothing(sample):
    sample.record()
    with sample.operations.open("ab") as changed:
        changed.write(b"\n# different file\n")
    status, out, err, report = sample.rerun()
    assert status == 2 and report is None and out == ""
    assert (
        err
        == "vcf-gauntlet: The record was not made with the commands of this version.\n"
    )
    assert sample.log() == []


def test_changed_input_hash_stops_comparison(sample):
    sample.record()
    rows = observations(sample.recorded)
    rows[1]["input_sha256"] = "0" * 64
    (sample.recorded / "observations.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    status, out, err, report = sample.rerun()
    assert status == 2 and out == "" and report is None
    assert (
        err.splitlines()[-1]
        == "vcf-gauntlet: The record was not made with the test files of this version."
    )


@pytest.mark.parametrize("value", ["0", "-1", "inf", "nan"])
def test_invalid_timeout(sample, value):
    sample.record()
    status, out, err, report = sample.rerun(None, "--timeout", value)
    assert status == 2 and out == "" and report is None
    assert "timeout must be a finite positive number of seconds" in err
    assert sample.log() == []


@pytest.mark.parametrize("stop", ["SIGTERM", "KeyboardInterrupt", "start error"])
def test_stop_or_error_during_step_removes_working_files(sample, monkeypatch, stop):
    sample.record()
    scratch_dirs = []
    real_run = subprocess.run

    def interrupt(args, **kwargs):
        if "rerun-step" in args:
            scratch_dirs.append(Path(kwargs["cwd"]))
            assert all(path.is_dir() for path in scratch_dirs + sample.builds)
            if stop == "SIGTERM":
                handler = signal.getsignal(signal.SIGTERM)
                assert callable(handler)
                handler(signal.SIGTERM, None)
            if stop == "KeyboardInterrupt":
                raise KeyboardInterrupt
            raise OSError("cannot start this step")
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", interrupt)
    status, out, err, report = sample.rerun()
    assert out == "" and report is None and sample.builds and scratch_dirs
    assert all(not path.exists() for path in scratch_dirs)
    if stop == "start error":
        assert status == 2 and "read step 1: cannot start this step" in err
    else:
        assert status == (128 + signal.SIGTERM if stop == "SIGTERM" else 130)
        assert err.splitlines()[-1] == "vcf-gauntlet: Stopped before the end."


def test_rerun_takes_programs_from_path_even_for_an_operation_with_env(sample):
    prefix = sample.directory / "other environment"
    (prefix / "bin").mkdir(parents=True)
    sample.record(definition(env="extra"), None, "--env", f"extra={prefix}")
    status, out, _, report = sample.rerun()
    assert status == 0 and "RESULT: all 2 runs gave the recorded result." in out
    assert report["runs"] == 2 and report["not_run"] == []


def test_one_found_tool_and_one_unavailable_tool(sample):
    sample.record(definition("first", "first") + definition("last", "last"))
    status, out, err, report = sample.rerun({"version:first": {"exit": 4}})
    assert status == 0 and report["runs"] == 2 and report["other_result"] == 0
    assert (
        "Tools found: 1 of 2" in out
        and "RESULT: all 2 runs gave the recorded result." in out
    )
    assert "NOT RUN (1)\n  first:" in out and [
        r["tool"] for r in report["not_run"]
    ] == ["first"]
    assert "For a methods section: " + report["citation"]["methods"] in out
    assert err == "last: 2 runs with last version 1\n"


def test_version_pattern_uses_first_matching_line(sample):
    sample.record(
        definition(version_pattern="^Release"),
        {"version:fake": {"version": "launcher\nRelease 1\nanother line"}},
    )
    status, out, _, report = sample.rerun(
        {"version:fake": {"version": "other launcher\nRelease 2\nRelease 3"}}
    )
    assert status == 0 and report["other_result"] == 0
    assert "  Yours: Release 2\n  Recorded: Release 1\n" in out
    assert report["tools"][0]["version"] == "Release 2"
