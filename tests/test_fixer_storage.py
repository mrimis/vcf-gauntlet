"""Exercise publication failures, line accounting and scratch file lifetimes."""

import json
from pathlib import Path

import pytest

from vcf_gauntlet import fix_rewrite, fixer
from vcf_gauntlet.cli import main

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
BASE = CORPUS / "base.vcf"


def no_link(*args):
    raise OSError("Hard links unavailable")


def test_publish_by_exclusive_copy(tmp_path, monkeypatch):
    monkeypatch.setattr(fixer.os, "link", no_link)
    out = tmp_path / "fixed.vcf"
    verified = []
    compare = fixer._verified_copy

    def verify(candidate, plain, compressed):
        compare(candidate, plain, compressed)
        verified.append(candidate)

    monkeypatch.setattr(fixer, "_verified_copy", verify)
    assert main(["fix", str(BASE), "--out", str(out)]) == 0
    assert out in verified
    assert out.read_bytes() == BASE.read_bytes()


def test_fallback_preserves_concurrent_output(tmp_path, monkeypatch, capsys):
    out = tmp_path / "fixed.vcf"

    def claim_output(stage, dest):
        dest.write_bytes(b"other file")
        no_link()

    monkeypatch.setattr(fixer.os, "link", claim_output)
    assert main(["fix", str(BASE), "--out", str(out)]) == 2
    assert "The output file exists already." in capsys.readouterr().err
    assert out.read_bytes() == b"other file"


@pytest.mark.parametrize("failure", ["copy", "verification"])
def test_fallback_failure_removes_its_output(tmp_path, monkeypatch, failure):
    out = tmp_path / "fixed.vcf"
    copy = fixer.shutil.copyfileobj

    def faulty_copy(src, dest):
        if Path(dest.name) == out:
            dest.write(b"incomplete")
            if failure == "copy":
                raise OSError("Write failed")
        else:
            copy(src, dest)

    monkeypatch.setattr(fixer.os, "link", no_link)
    monkeypatch.setattr(fixer.shutil, "copyfileobj", faulty_copy)
    assert main(["fix", str(BASE), "--out", str(out)]) == 2
    assert list(tmp_path.iterdir()) == []


def test_work_folder_permission_error(tmp_path, monkeypatch, capsys):
    def deny(*args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(fixer, "TemporaryDirectory", deny)
    assert main(["fix", str(BASE), "--out", str(tmp_path / "fixed")]) == 2
    report = capsys.readouterr()
    assert (
        report.err == "vcf-gauntlet: The folder of the output file cannot be written.\n"
    )
    assert report.out == ""


def test_counts_bare_cr_repaired_in_the_same_round(tmp_path, capsys):
    source, out = tmp_path / "input", tmp_path / "fixed"
    source.write_bytes(
        (CORPUS / "defects/VG008-crlf-line-endings.vcf").read_bytes()[:-1]
    )
    json_out = tmp_path / "report.json"
    assert main(["fix", str(source), "--out", str(out), "--json", str(json_out)]) == 0
    assert json.loads(json_out.read_bytes())["rounds"] == 1
    report = capsys.readouterr().out
    assert "Found: 69 (lines)" in report
    assert "Done: 70 lines now end with a line feed alone." in report
    assert out.read_bytes() == BASE.read_bytes()


def test_sort_frees_consumed_source_and_tables(tmp_path, monkeypatch):
    source = next((CORPUS / "defects").glob("VG004-*.vcf"))
    out = tmp_path / "fixed"
    check_round = fix_rewrite._verify
    replay = fix_rewrite._Sort.records
    events = []

    def sorted_records(sort):
        assert not list(tmp_path.rglob("input.vcf"))
        events.append("replay")
        yield from replay(sort)

    def verify_round(path, *args):
        assert not list(path.parent.rglob("*.sqlite"))
        events.append("verify")
        check_round(path, *args)

    monkeypatch.setattr(fix_rewrite._Sort, "records", sorted_records)
    monkeypatch.setattr(fix_rewrite, "_verify", verify_round)
    assert main(["fix", str(source), "--out", str(out)]) == 0
    assert events == ["replay", "verify"]
    assert out.read_bytes() == BASE.read_bytes()
