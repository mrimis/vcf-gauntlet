import hashlib
import json
import shutil
from pathlib import Path

import pytest

from vcf_gauntlet import CITATION_URL, __version__, cli
from vcf_gauntlet.many_report import render_tsv, summarize, unread_row

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
BASE = "corpus/base.vcf"
VG001 = "corpus/defects/VG001-contig-names-unprefixed.vcf"
VG004 = "corpus/defects/VG004-positions-unsorted.vcf"
VG015 = "corpus/defects/VG015-positions-zero-based.vcf"
LIMITS = "Limits: the check looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems."
REPORT_ONE = f"""Files: 4
Reference: reference.fa

RESULT: known defects found in 3 of 4 files.

DEFECTS FOUND (3)
  VG001  Contig names without the chr prefix: 1 file
  VG004  Two neighbouring records out of order: 1 file
  VG015  Positions one too small on one contig: 1 file

FILES WITH A DEFECT (3)
  VG001-contig-names-unprefixed.vcf: VG001
  VG004-positions-unsorted.vcf: VG004
  VG015-positions-zero-based.vcf: VG015

Written to gauntlet: summary.tsv, summary.json, vcf-gauntlet_mqc.json and 4 reports in the folder reports
{LIMITS}
"""
REPORT_TWO = f"""Files: 6
Reference: none given. The checks that need one did not run.
Unreadable lines: in 1 file. summary.tsv has the number for each file.

RESULT: known defects found in 1 of 4 files. 2 files could not be read.

DEFECTS FOUND (1)
  VG004  Two neighbouring records out of order: 1 file

FILES WITH A DEFECT (1)
  s2_calls.vcf: VG004

NOT READ (2)
  empty.vcf: The VCF has no #CHROM line.
  nothere.vcf.gz: The VCF file could not be read.

Written to out: summary.tsv, summary.json, vcf-gauntlet_mqc.json and 4 reports in the folder reports
{LIMITS}
"""
OUT_DIRS = {1: "gauntlet", 2: "out", 3: "all"}
TSV_DIGESTS = {
    1: (729, "7450ea6e35b753681386398e663c73cb60a355d94d7aeaf371334725e5b30497"),
    2: (737, "5d2be2b2276922218380c32656912c474cdd3281f62a7b07a8b60c7cfa92770d"),
    3: (3563, "e47832088157e1aa9fb8881a0ca1cafb4b3defd254e94a59e238bdcc2289c8e0"),
}
DATA_DIGESTS = {
    1: "f8da22c610f84d401805d654be0ab3af7fc651f4be9b22cba9f61bd4265a4209",
    2: "0479b62ec6d2d50902aeea0d7069200b7f3951bace30bc0cd2589d49d12b657a",
    3: "7e13a75d245b38da5aafdbefad4b7d99065f491be48f2cdbcb2e150a62c3dd71",
}


def inputs(case):
    if case == 1:
        return [BASE, VG001, VG004, VG015]
    if case == 3:
        return [
            BASE,
            *sorted(p.as_posix() for p in Path("corpus/defects").glob("*.vcf")),
        ]
    paths = ["s1/calls.vcf", "s2/calls.vcf", "s3/Calls.vcf", "s4/calls.vcf"]
    for path, original in zip(
        map(Path, paths), [BASE, VG004, VG015, BASE], strict=True
    ):
        path.parent.mkdir()
        shutil.copyfile(original, path)
    with Path(paths[-1]).open("ab") as handle:
        handle.write(b"x\n")
    Path("empty.vcf").touch()
    return [*paths, "empty.vcf", "./s1/calls.vcf", "nothere.vcf.gz"]


def without_citation(stdout):
    return "".join(
        line
        for line in stdout.splitlines(keepends=True)[1:]
        if not line.startswith(("Cite: ", "For a methods section: "))
    ).encode("utf-8")


def read_json(path):
    data = json.loads(path.read_bytes())
    assert (
        path.read_bytes()
        == (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
    )
    return data


def digest(data):
    return hashlib.sha256(
        json.dumps(data, ensure_ascii=False, indent=2).encode()
    ).hexdigest()


def check_mixed_files(summary, table, output, stderr):
    names = [
        "s1_calls.vcf",
        "s2_calls.vcf",
        "s3_Calls.vcf",
        "s4_calls.vcf",
        "empty.vcf",
        "nothere.vcf.gz",
    ]
    assert stderr == "".join(
        f"File {i} of 6: {name}\n" for i, name in enumerate(names, 1)
    )
    methods = (
        f"4 VCF files were checked with vcf-gauntlet {__version__} ({CITATION_URL}). "
        "1 file had at least one of its 23 catalogued defects. "
        "No reference was given, so the checks that need one did not run. 2 files could not be read."
    )
    assert f"For a methods section: {methods}" in output.splitlines()
    assert summary["citation"]["methods"] == methods
    assert list(summary) == [
        "tool",
        "version",
        "command",
        "reference",
        "files",
        "read",
        "not_read",
        "with_defects",
        "with_unreadable_lines",
        "defects",
        "results",
        "citation",
    ]
    assert list(summary.values())[:9] == [
        "vcf-gauntlet",
        __version__,
        "check-many",
        None,
        6,
        4,
        2,
        1,
        1,
    ]
    assert [row["name"] for row in summary["results"]] == names
    second, fourth, fifth = (summary["results"][i] for i in [1, 3, 4])
    assert list(second) == [
        "name",
        "file",
        "status",
        "reason",
        "records",
        "samples",
        "unreadable_lines",
        "found",
        "not_checked",
        "defects",
        "report",
    ]
    assert second["found"] == 1 and second["not_checked"] == 7
    assert second["report"] == "reports/s2_calls.vcf.txt"
    assert second["defects"]["VG004"] == {"status": "found", "count": 1}
    assert (fourth["unreadable_lines"], fourth["found"]) == (1, 0)
    assert (
        fifth["status"] == "not_read"
        and fifth["reason"] == "The VCF has no #CHROM line."
    )
    assert all(value is None for value in list(fifth.values())[4:])
    vg004 = next(d for d in summary["defects"] if d["id"] == "VG004")
    assert list(vg004) == ["id", "title", "url", "files"] and vg004["files"] == 1
    assert table["data"]["empty.vcf"] == {"result": "file not read"}
    checked_ids = [
        k for k, v in second["defects"].items() if v["status"] != "not_checked"
    ]
    assert list(table["data"]["s2_calls.vcf"]) == [
        "found",
        "result",
        "not_checked",
        "records",
        "samples",
        "unreadable_lines",
        *checked_ids,
    ]


@pytest.mark.parametrize("case", [1, 2, 3])
def test_example_reports_and_tables(case, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    shutil.copytree(CORPUS, "corpus")
    files = inputs(case)
    reference_args = [] if case == 2 else ["--reference", "corpus/reference.fa"]
    out = Path(OUT_DIRS[case])
    status = cli.main(["check-many", *files, *reference_args, "--out", str(out)])
    assert status == (2 if case == 2 else 1)
    output, stderr = capsys.readouterr()
    body = without_citation(output)
    if case in (1, 2):
        assert body == {1: REPORT_ONE, 2: REPORT_TWO}[case].encode()
    else:
        assert len(body.splitlines()) == 55 and len(body) == 2508
        assert (
            hashlib.sha256(body).hexdigest()
            == "48acb5b8135df50a24f6532e42c8c475b83fdd4c79f789b5354426297dce865c"
        )
        assert b"RESULT: known defects found in 23 of 24 files.\n" in body
        listed = (
            body.split(b"FILES WITH A DEFECT (23)\n")[1].split(b"\n\n")[0].splitlines()
        )
        assert (
            len(listed) == 21
            and listed[-1] == b"  and 3 more. summary.tsv lists every file."
        )
    tsv = (out / "summary.tsv").read_bytes()
    assert (len(tsv), hashlib.sha256(tsv).hexdigest()) == TSV_DIGESTS[case]
    summary = read_json(out / "summary.json")
    table = read_json(out / "vcf-gauntlet_mqc.json")
    assert list(table) == [
        "id",
        "section_name",
        "description",
        "section_href",
        "plot_type",
        "pconfig",
        "headers",
        "data",
    ]
    assert list(table["pconfig"]) == ["id", "title", "col1_header"]
    assert (
        digest(table["headers"])
        == "aadc941e978426557303a8ed9b266c6d33da9637e7a5ed2322fa7574ba1903e4"
    )
    assert digest(table["data"]) == DATA_DIGESTS[case]
    if case == 2:
        check_mixed_files(summary, table, output, stderr)
    assert set(p.name for p in out.iterdir()) == {
        "summary.tsv",
        "summary.json",
        "vcf-gauntlet_mqc.json",
        "reports",
    }
    read_rows = [row for row in summary["results"] if row["status"] == "checked"]
    assert sorted(p.name for p in (out / "reports").iterdir()) == sorted(
        f"{row['name']}.txt" for row in read_rows
    )
    for row in read_rows:
        assert cli.main(["check", row["file"], *reference_args]) == bool(row["found"])
        assert (out / row["report"]).read_bytes() == capsys.readouterr().out.encode()


def test_tsv_cell_delimiters_are_spaces():
    summary = summarize([unread_row("row", "path\twith\ra\nline", "a\r\nb")], None)
    row = render_tsv(summary).splitlines()[1].split("\t")
    assert row[:4] == ["row", "path with a line", "not_read", "a  b"]
    assert all(value == "" for value in row[4:])


@pytest.mark.parametrize(
    ("files", "result"),
    [
        (["base"], "no known defect found in the file."),
        (["base", "base"], "no known defect found in 2 files."),
        (
            ["bad", "missing"],
            "known defects found in the file. 1 file could not be read.",
        ),
        (["base", "bad"], "known defects found in 1 of 2 files."),
        (["missing"] * 21, "no file could be read."),
    ],
)
def test_result_forms(files, result, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    paths = []
    for i, kind in enumerate(files):
        path = f"{i}.vcf"
        if kind != "missing":
            shutil.copyfile(
                CORPUS
                / ("base.vcf" if kind == "base" else Path(VG004).relative_to("corpus")),
                path,
            )
        paths.append(path)
    cli.main(["check-many", *paths, "--out", "out"])
    lines = capsys.readouterr().out.splitlines()
    assert f"RESULT: {result}" in lines
    if all(kind == "missing" for kind in files):
        start = lines.index("NOT READ (21)") + 1
        assert lines[start : start + 20] == [
            f"  {i}.vcf: The VCF file could not be read." for i in range(20)
        ]
        assert lines[start + 20 : start + 22] == [
            "  and 1 more. summary.tsv lists every file.",
            "",
        ]
        assert not any(line.startswith("For a methods section:") for line in lines)


def test_input_spelling_and_unreadable_lines_in_two_files(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    for path in ("a.vcf", "b.vcf"):
        Path(path).write_bytes((CORPUS / "base.vcf").read_bytes() + b"x\n")
    assert cli.main(["check-many", "./a.vcf", "b.vcf", "--out", "out"]) == 0
    assert (
        "Unreadable lines: in 2 files. summary.tsv has the number for each file."
        in capsys.readouterr().out.splitlines()
    )
    assert (
        Path("out/summary.tsv").read_text().splitlines()[1].split("\t")[1] == "./a.vcf"
    )
