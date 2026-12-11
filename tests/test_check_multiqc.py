import hashlib
import json
import os
from pathlib import Path

import pytest

from vcf_gauntlet import cli

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
BASE = CORPUS / "base.vcf"
REFERENCE = CORPUS / "reference.fa"
SHIFTED = CORPUS / "defects/VG015-positions-zero-based.vcf"


def digest(value):
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    ).hexdigest()


@pytest.mark.parametrize(
    ("file", "reference", "data_digest"),
    [
        (
            BASE,
            REFERENCE,
            "5466f409933e6dee126e8af3b9f4afba8e0766fe9a0969e715cf95775c84c079",
        ),
        (
            SHIFTED,
            None,
            "614027b88ccfe100a298bf6b59de1905fccabcf92c64aaec4de4296c18155299",
        ),
    ],
)
def test_single_table_matches_check(file, reference, data_digest, tmp_path, capsys):
    args = ["check", str(file)]
    if reference is not None:
        args += ["--reference", str(reference)]
    status = cli.main(args)
    text = capsys.readouterr()
    dest = tmp_path / "sample_mqc.json"
    report = tmp_path / "report.json"
    assert cli.main([*args, "--json", str(report), "--multiqc", str(dest)]) == status
    assert capsys.readouterr() == text
    table = json.loads(dest.read_bytes())
    assert list(table["data"]) == [file.name]
    assert table["data"][file.name]["found"] == json.loads(report.read_bytes())["found"]
    assert digest(table["data"]) == data_digest
    assert (
        digest(table["headers"])
        == "aadc941e978426557303a8ed9b266c6d33da9637e7a5ed2322fa7574ba1903e4"
    )


def test_single_table_keeps_status_one(tmp_path, capsys):
    args = ["check", str(SHIFTED), "--reference", str(REFERENCE)]
    assert cli.main(args) == 1
    text = capsys.readouterr()
    dest = tmp_path / "found_mqc.json"
    assert cli.main([*args, "--multiqc", str(dest)]) == 1
    assert capsys.readouterr() == text
    assert json.loads(dest.read_bytes())["data"][SHIFTED.name]["result"] == "VG015"


@pytest.mark.parametrize("case", ["wrong ending", "same path", "hard link"])
def test_invalid_table_options_precede_check(case, tmp_path, capsys, monkeypatch):
    def unexpected_read(*args):
        pytest.fail("the checker read the VCF before validating output paths")

    monkeypatch.setattr(cli, "check_file", unexpected_read)
    report = tmp_path / "report_mqc.json"
    target = report
    expected = "Choose different files for --json and --multiqc."
    if case == "wrong ending":
        target = report = tmp_path / "report.json"
        expected = "The name of the MultiQC file must end with _mqc.json."
    elif case == "same path":
        target = tmp_path / "subfolder" / ".." / report.name
    else:
        report.write_bytes(b"original")
        target = tmp_path / "linked_mqc.json"
        os.link(report, target)
    assert (
        cli.main(["check", str(BASE), "--multiqc", str(target), "--json", str(report)])
        == 2
    )
    assert capsys.readouterr() == ("", f"vcf-gauntlet: {expected}\n")
    if case == "hard link":
        assert report.read_bytes() == target.read_bytes() == b"original"


def test_unreadable_vcf_writes_no_table(tmp_path, capsys):
    dest = tmp_path / "sample_mqc.json"
    assert (
        cli.main(["check", str(tmp_path / "missing.vcf"), "--multiqc", str(dest)]) == 2
    )
    assert capsys.readouterr() == (
        "",
        "vcf-gauntlet: The VCF file could not be read.\n",
    )
    assert not dest.exists()


def test_table_path_is_checked_against_input_after_writing_report(tmp_path, capsys):
    file = tmp_path / "input_mqc.json"
    file.write_bytes(BASE.read_bytes())
    report = tmp_path / "report.json"
    assert (
        cli.main(["check", str(file), "--json", str(report), "--multiqc", str(file)])
        == 2
    )
    assert capsys.readouterr() == (
        "",
        "vcf-gauntlet: Choose a JSON output file separate from the input files.\n",
    )
    assert file.read_bytes() == BASE.read_bytes()
    assert json.loads(report.read_bytes())["file"] == file.name
