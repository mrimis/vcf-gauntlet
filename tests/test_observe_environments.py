import json
import os
import sys

import pytest
from test_observe import observations, observe, operation, sample_corpus, script, step


def test_named_environments_apply_to_each_version_and_step(tmp_path, monkeypatch):
    corpus = sample_corpus(tmp_path, include_defect=True)
    ops, repairs = tmp_path / "ops.toml", tmp_path / "repairs.toml"
    inherited = str(tmp_path / "inherited path")
    monkeypatch.setenv("PATH", inherited)
    monkeypatch.chdir(tmp_path)
    paths = {"default": inherited}
    mappings = []
    for name in ("r", "second-2"):
        folder = tmp_path / f"environment={name}"
        (folder / "bin").mkdir(parents=True)
        paths[name] = str(folder / "bin") + os.pathsep + inherited
        mappings.extend(["--env", f"{name}={folder.name}"])

    def show_path(label):
        return [
            sys.executable,
            "-c",
            "import os, sys; print(sys.argv[1] + os.environ['PATH'], file=sys.stderr)",
            label,
        ]

    steps = [{"args": show_path(label)} for label in ("first ", "second ")]
    version = show_path("version ")
    ops.write_text(
        operation("a-r", steps, tool="R stand-in", version_command=version, env="r")
        + operation("z-default", steps, version_command=version),
        encoding="utf-8",
    )
    repairs.write_text(
        operation(
            "repair",
            steps,
            table="repair",
            title="One repair",
            defects=["VG004"],
            version_command=version,
            env="second-2",
        ),
        encoding="utf-8",
    )
    out = tmp_path / "results"
    assert observe(ops, corpus, out, "--repairs", repairs, *mappings) == 0
    rows = observations(out)
    rows.extend(
        json.loads(line) for line in (out / "repairs.jsonl").read_bytes().splitlines()
    )
    assert len(rows) == 6
    for row in rows:
        key = {"a-r": "r", "z-default": "default", "repair": "second-2"}[
            row.get("operation", row.get("repair"))
        ]
        assert row["tool_version"] == "version " + paths[key]
        assert row["stderr_tail"] == ["first " + paths[key], "second " + paths[key]]
        assert row["steps"] == steps
        assert "env" not in row
    assert os.environ["PATH"] == inherited


@pytest.mark.parametrize(
    ("values", "message"),
    [
        ([], "missing --env for: r"),
        (["unused={folder}"], "--env 'unused' is unused"),
        (["r={folder}", "r={folder}"], "duplicate --env name 'r'"),
        (["r"], "--env requires NAME=FOLDER"),
        (["={folder}"], "--env requires NAME=FOLDER"),
        (["r="], "--env requires NAME=FOLDER"),
        (["R={folder}"], "invalid --env name 'R'"),
        (["r={folder}/absent"], "requires a bin directory"),
        (["r={folder}/file-bin"], "requires a bin directory"),
    ],
)
def test_invalid_environment_options_stop_before_any_tool(
    tmp_path, capsys, values, message
):
    corpus = sample_corpus(tmp_path, include_defect=True)
    marker = tmp_path / "tool-ran"
    tools = {"version_command": script("mark", marker)}
    steps = [step("mark", marker)]
    ops = tmp_path / "operations.toml"
    ops.write_text(operation("ordinary", steps, **tools), encoding="utf-8")
    repairs = tmp_path / "repairs.toml"
    repairs.write_text(
        operation(
            "repair",
            steps,
            table="repair",
            title="Repair",
            defects=["VG004"],
            env="r",
            **tools,
        ),
        encoding="utf-8",
    )
    (tmp_path / "bin").mkdir()
    (tmp_path / "file-bin").mkdir()
    (tmp_path / "file-bin" / "bin").touch()
    options = [
        arg for value in values for arg in ("--env", value.format(folder=tmp_path))
    ]
    out = tmp_path / "results"
    assert observe(ops, corpus, out, "--repairs", repairs, *options) == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert len(captured.err.splitlines()) == 1 and message in captured.err
    assert not marker.exists() and not out.exists()


@pytest.mark.parametrize("name", ["", "R", "a_b", "r.env", "two words", 5])
def test_invalid_environment_name_in_toml(tmp_path, capsys, name):
    ops = tmp_path / "operations.toml"
    marker = tmp_path / "tool-ran"
    ops.write_text(operation("one", [step("mark", marker)], env=name), encoding="utf-8")
    assert observe(ops, tmp_path, tmp_path / "out") != 0
    assert (
        "env must be a name made of lower-case letters, digits and hyphens"
        in capsys.readouterr().err
    )
    assert not marker.exists()


def test_missing_operation_environment_stops_before_version_command(tmp_path, capsys):
    corpus = sample_corpus(tmp_path)
    marker = tmp_path / "tool-ran"
    steps = [step("mark", marker)]
    ops = tmp_path / "operations.toml"
    ops.write_text(
        operation("a-default", steps, version_command=script("mark", marker))
        + operation("z-reader", steps, env="r"),
        encoding="utf-8",
    )
    assert observe(ops, corpus, tmp_path / "out") == 2
    assert capsys.readouterr().err.splitlines() == [
        "vcf-gauntlet: missing --env for: r"
    ]
    assert not marker.exists()
