import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
EXAMPLES = ROOT / "examples"
STAND_IN = EXAMPLES / "toy_tool.py"
MODULE = EXAMPLES / "test_with_vcf_gauntlet.py"
REJECTED = {"VG002", "VG004", "VG008", "VG009", "VG012", "VG020"}


def expected_statuses(corpus):
    manifest = json.loads((corpus / "manifest.json").read_bytes())
    cases = {
        corpus / row["path"]: row["defect_id"]
        for row in manifest["files"]
        if row["path"].endswith(".vcf")
    }
    assert cases[corpus / "base.vcf"] is None
    assert len(cases) == 24
    assert set(cases.values()) == {None, *(f"VG{i:03d}" for i in range(1, 24))}
    return {path: int(defect_id in REJECTED) for path, defect_id in cases.items()}


def run_example_pytest(target, cwd):
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(target)],
        env={**os.environ, "VCF_GAUNTLET_CORPUS": str(CORPUS)},
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def test_release_example_on_the_development_corpus(tmp_path):
    result = run_example_pytest(MODULE, tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "3 failed, 21 passed" in result.stdout
    missing = {"VG021", "VG022", "VG023"}
    failed = re.findall(
        r"^FAILED .*::test_defect\[(VG\d+)\]", result.stdout, re.MULTILINE
    )
    assert set(failed) == missing
    for defect_id in missing:
        assert f"Missing decision for {defect_id}" in result.stdout
    assert len(MODULE.read_text(encoding="utf-8").splitlines()) < 60


def test_example_fails_for_a_defect_without_a_decision(tmp_path):
    target = tmp_path / MODULE.name
    original = MODULE.read_text(encoding="utf-8")
    decision = '    "VG001": "accept",\n'
    assert original.count(decision) == 1
    target.write_text(original.replace(decision, ""), encoding="utf-8")
    shutil.copyfile(STAND_IN, tmp_path / STAND_IN.name)
    result = run_example_pytest(f"{target}::test_defect[VG001]", tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "Missing decision for VG001" in result.stdout


def test_stand_in_decisions_on_all_corpus_vcfs():
    for path, expected in expected_statuses(CORPUS).items():
        result = subprocess.run([sys.executable, STAND_IN, path], capture_output=True)
        assert result.returncode == expected, (path.name, result.stderr)
        assert result.stdout == b""
        assert len(result.stderr.splitlines()) == expected, path.name


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"unknown\t1\r", "Carriage return"),
        (b"unknown\t1", "Missing final line feed"),
        (b"##contig=<ID=c>\nc\t2\nc\t1\nunknown\t1\nc\t3\n", "no contig declaration"),
        (
            b"##contig=<ID=c>\n##contig=<ID=d>\nc\t2\nc\t1\nd\t3\nc\t3\n",
            "more than one block",
        ),
    ],
)
def test_stand_in_reports_the_first_failed_rule(tmp_path, data, reason):
    sample = tmp_path / "input.vcf"
    sample.write_bytes(data)
    result = subprocess.run([sys.executable, STAND_IN, sample], capture_output=True)
    assert result.returncode == 1
    assert reason in result.stderr.decode()


@pytest.mark.skipif(sys.platform == "win32", reason="requires a POSIX shell")
def test_shell_example_matches_the_stand_in(tmp_path):
    corpus = shutil.copytree(CORPUS, tmp_path / "corpus with spaces")
    result = subprocess.run(
        ["sh", EXAMPLES / "run_all.sh", corpus, sys.executable, STAND_IN],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    lines = result.stdout.splitlines()
    assert len(lines) == 24 and result.stderr == ""
    statuses = {}
    for line in lines:
        status, path = line.split("\t")
        statuses[Path(path)] = int(status)
    assert statuses == expected_statuses(corpus)


def test_hosted_adoption_job_runs_the_reader_commands():
    workflow = (EXAMPLES / "github-actions.yml").read_text(encoding="utf-8")
    checks = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    adoption = checks.split("  adoption-example:\n", 1)[1]
    adoption = re.split(r"^  [\w-]+:\s*$", adoption, maxsplit=1, flags=re.MULTILINE)[0]
    assert "name: Adoption example" in adoption
    commands = r"^\s*(?:- )?run: (.+)$"
    reader = re.findall(commands, workflow, re.MULTILINE)
    assert len(reader) == 4
    assert re.findall(commands, adoption, re.MULTILINE) == [
        command.replace(MODULE.name, "examples/" + MODULE.name) for command in reader
    ]
    for source in (workflow, adoption):
        assert "VCF_GAUNTLET_CORPUS: vcf-gauntlet-corpus" in source
    actions = r"^\s*- uses: (actions/(?:checkout|setup-python)@[^\s]+)$"
    assert re.findall(actions, workflow, re.MULTILINE) == re.findall(
        actions, adoption, re.MULTILINE
    )
