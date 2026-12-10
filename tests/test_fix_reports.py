"""Compare both report formats to the reviewed wording and actual command runs."""

import copy
import json
import re
from pathlib import Path

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.check_report import check_file, render_report
from vcf_gauntlet.cli import main
from vcf_gauntlet.fix_report import (
    BREAKEND_REASON,
    MISMATCH_REASON,
    NO_COMPARISON_REASON,
    NO_REFERENCE_REASON,
    TWIN_REASON,
    build_fix_report,
    render_fix_report,
)

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
REFERENCE = CORPUS / "reference.fa"
FIXABLE = {
    "VG001",
    "VG002",
    "VG003",
    "VG004",
    "VG008",
    "VG009",
    "VG010",
    "VG012",
    "VG013",
    "VG019",
    "VG020",
}
PROMPT = (ROOT / "docs/prompts/task-15.md").read_text(encoding="utf-8")
URL = "https://doi.org/10.5281/zenodo.25027971"


def corpus_file(name):
    return (
        next((CORPUS / "defects").glob(name + "-*.vcf"))
        if name
        else CORPUS / "base.vcf"
    )


def test_full_fix_report_from_command(tmp_path, capsys):
    source = corpus_file("VG009")
    out = tmp_path / "fixed.vcf.gz"
    report_file = tmp_path / "fix.json"
    assert (
        main(
            [
                "fix",
                str(source),
                "--reference",
                str(REFERENCE),
                "--out",
                str(out),
                "--json",
                str(report_file),
            ]
        )
        == 0
    )
    capture = capsys.readouterr()
    expected = PROMPT.split("\nTHE REPORT FOR D6\n", 1)[1].split(
        "\n\nBEFORE YOU FINISH", 1
    )[0]
    assert capture.out == expected.replace("0.1.0", __version__) + "\n"
    assert not capture.err
    result = json.loads(report_file.read_bytes())
    assert list(result) == [
        "tool",
        "version",
        "command",
        "file",
        "reference",
        "output",
        "format",
        "rounds",
        "records_in",
        "records_out",
        "dropped_copies",
        "unreadable_lines",
        "fixed",
        "not_fixed",
        "before",
        "after",
        "citation",
    ]
    (block,) = result["fixed"]
    assert list(block) == ["id", "title", "count", "unit", "done", "new"]
    assert block["id"] == "VG009" and block["count"] == 60 and not block["new"]
    assert result["not_fixed"] == []
    assert result["rounds"] == 1 and result["dropped_copies"] == 0
    assert list(result["citation"]) == ["cite", "methods"]
    for label, name in (("Cite", "cite"), ("For a methods section", "methods")):
        assert f"\n{label}: {result['citation'][name]}\n" in capture.out
    for key, target, code in (("before", source, 1), ("after", out, 0)):
        path = tmp_path / (key + ".json")
        assert (
            main(
                [
                    "check",
                    str(target),
                    "--reference",
                    str(REFERENCE),
                    "--json",
                    str(path),
                ]
            )
            == code
        )
        assert result[key] == json.loads(path.read_bytes())


def test_check_instructions_and_citation_placement():
    report = check_file(corpus_file("VG015"), REFERENCE)
    instructions = PROMPT.split("C1. Catalogue.", 1)[1].split("\n\nC2.", 1)[0]
    expected = dict(re.findall(r"^(VG\d+): (.+)$", instructions, re.MULTILINE))
    assert {d["id"]: d["fix"] for d in report["defects"]} == expected
    assert {d["id"] for d in report["defects"] if d["fixable"]} == FIXABLE
    lines = render_report(report).splitlines()
    where = lines.index(
        "  Fix: The fixer leaves this defect alone. A repair would change positions."
    )
    assert lines[where + 1 : where + 3] == [
        "  Repairs recorded for the test file: Add one to POS on chr3 (awk)",
        "  More: https://mrimis.github.io/vcf-gauntlet/defects/VG015.html",
    ]
    assert [line.split(": ", 1)[0] for line in lines[-4:]] == [
        "Recorded with",
        "Cite",
        "For a methods section",
        "Limits",
    ]
    assert list(report["citation"]) == ["cite", "methods"]
    assert lines[-3] == "Cite: " + report["citation"]["cite"]
    assert lines[-2] == "For a methods section: " + report["citation"]["methods"]


@pytest.mark.parametrize(
    ("defect", "reference", "methods"),
    [
        (None, REFERENCE, "The check found none of the 20 catalogued defects."),
        (
            None,
            None,
            "The check found none of the 13 catalogued defects that it could look for. 7 of its 20 checks did not run.",
        ),
        ("VG015", REFERENCE, "The check found 1 of the 20 catalogued defects: VG015."),
        (
            "VG008",
            None,
            "The check found 1 of the 20 catalogued defects: VG008. 7 of its 20 checks did not run.",
        ),
    ],
)
def test_check_methods(defect, reference, methods):
    report = check_file(corpus_file(defect), reference)
    assert (
        report["citation"]["methods"]
        == f"The VCF file was checked with vcf-gauntlet {__version__} ({URL}). {methods}"
    )


def test_done_lines_and_first_counts():
    before = check_file(corpus_file(None), REFERENCE)
    after = copy.deepcopy(before)
    section = PROMPT.split('B2. The line after "Done:".', 1)[1].split("\n\nB3.", 1)[0]
    actions = {
        key: re.findall(r'"([^"]+)"', line)
        for key, line in re.findall(r"^(VG\d+): (.+)$", section, re.MULTILINE)
    }
    assert set(actions) == FIXABLE
    first_counts = {key: i + 5 for i, key in enumerate(sorted(actions))}
    for n in (1, 6):
        applied = dict.fromkeys(actions, n)
        result = build_fix_report(
            Path("input"),
            Path("output"),
            REFERENCE,
            before=before,
            after=after,
            rounds=2,
            first_counts=first_counts,
            applied=applied,
            held={},
        )
        assert [d["id"] for d in result["fixed"]] == sorted(actions)
        for d in result["fixed"]:
            forms = actions[d["id"]]
            expected = forms[0] if n == 1 else forms[-1].format(n=n)
            assert d["done"] == expected and d["new"]
            assert d["count"] == first_counts[d["id"]]
        assert result["dropped_copies"] == n
        assert (
            "  Note: the first check did not find this defect. It showed after another fix."
            in render_fix_report(result)
        )
    assert (
        "The fixer repaired 11 of the 20 catalogued defects: "
        + ", ".join(sorted(FIXABLE))
        + "."
    ) in result["citation"]["methods"]


@pytest.mark.parametrize(
    ("key", "held", "expected"),
    [
        (
            "VG001",
            BREAKEND_REASON,
            "The file has breakend alleles. They hold contig names, so the fixer changed no contig name.",
        ),
        (
            "VG001",
            TWIN_REASON,
            "A contig name and its twin both occur in the file, so the fixer changed no contig name.",
        ),
        (
            "VG002",
            NO_REFERENCE_REASON,
            "The fixer needs a reference for this. Run it again with --reference.",
        ),
        (
            "VG002",
            MISMATCH_REASON,
            "Records of the file differ from this reference, so the fixer took no contig lengths from it.",
        ),
        (
            "VG010",
            NO_COMPARISON_REASON,
            "No record could be compared with this reference, so the fixer took no contig lengths from it.",
        ),
        (
            "VG013",
            None,
            "The copies differ in another column. The fixer drops exact copies only.",
        ),
        ("VG003", None, "The defect is still found after the fix."),
        (
            "VG005",
            None,
            "The fixer leaves this defect alone. A repair would exchange alleles and change genotypes.",
        ),
    ],
)
def test_not_fixed_blocks_use_last_counts_and_reasons(key, held, expected):
    before = check_file(corpus_file("VG008"), REFERENCE)
    after = check_file(corpus_file(key), REFERENCE)
    result = build_fix_report(
        Path("input"),
        Path("output"),
        REFERENCE,
        before=before,
        after=after,
        rounds=1,
        first_counts={"VG008": 70, key: 999},
        applied={},
        held={key: held} if held else {},
    )
    (fixed,) = result["fixed"]
    assert fixed["count"] == 70 and not fixed["new"]
    assert fixed["done"] == "The defect is not found any more after the fixes above."
    (block,) = result["not_fixed"]
    assert list(block) == [
        "id",
        "title",
        "count",
        "unit",
        "reason",
        "new",
        "url",
        "repairs",
    ]
    assert block["new"] and block["reason"] == expected
    assert block["count"] == next(
        d["count"] for d in after["defects"] if d["id"] == key
    )
    text = render_fix_report(result)
    expected_repairs = next(d["repairs"] for d in after["defects"] if d["id"] == key)
    assert block["repairs"] == expected_repairs
    names = "; ".join(f"{r['title']} ({r['tool']})" for r in expected_repairs)
    assert (
        f"  Why: {expected}\n"
        "  Note: the first check did not find this defect. It showed after another fix.\n"
        f"  Repairs recorded for the test file: {names or 'none'}\n"
        f"  More: {block['url']}\n"
    ) in text


@pytest.mark.parametrize(
    ("defect", "expected"),
    [
        (
            "VG015",
            [
                {
                    "id": "awk-shift-pos-chr3",
                    "title": "Add one to POS on chr3",
                    "tool": "awk",
                }
            ],
        ),
        ("VG011", []),
    ],
)
def test_fix_reports_recorded_repairs(defect, expected, tmp_path, capsys):
    path = tmp_path / "report.json"
    assert (
        main(
            [
                "fix",
                str(corpus_file(defect)),
                "--reference",
                str(REFERENCE),
                "--out",
                str(tmp_path / "output.vcf"),
                "--json",
                str(path),
            ]
        )
        == 1
    )
    capture = capsys.readouterr()
    assert not capture.err
    result = json.loads(path.read_bytes())
    (remaining,) = result["not_fixed"]
    assert remaining["id"] == defect and list(remaining)[-1] == "repairs"
    assert remaining["repairs"] == expected
    assert all(list(row) == ["id", "title", "tool"] for row in remaining["repairs"])
    line = "  Repairs recorded for the test file: " + (
        "Add one to POS on chr3 (awk)" if expected else "none"
    )
    assert f"\n{line}\n  More: {remaining['url']}\n" in capture.out


@pytest.mark.parametrize(
    ("defect", "reference", "expected"),
    [
        (
            None,
            REFERENCE,
            "The fixer repaired no defect. The check of the output file found none of the 20 catalogued defects.",
        ),
        (
            None,
            None,
            "The fixer repaired no defect. The check of the output file found none of the 13 catalogued defects that it could look for. 7 of its 20 checks did not run.",
        ),
        (
            "VG007",
            REFERENCE,
            "The fixer repaired no defect. The output file still had 1 of the catalogued defects: VG007.",
        ),
        (
            "VG007",
            None,
            "The fixer repaired no defect. The output file still had 1 of the catalogued defects: VG007. 7 of its 20 checks did not run.",
        ),
    ],
)
def test_no_rewrite_methods(defect, reference, expected):
    path = corpus_file(defect)
    check = check_file(path, reference)
    result = build_fix_report(
        path,
        Path("same.vcf"),
        reference,
        before=check,
        after=check,
        rounds=0,
        first_counts={},
        applied={},
        held={},
    )
    assert result["citation"]["methods"] == (
        f"The VCF file was passed through the fixer of vcf-gauntlet {__version__} ({URL}). "
        + expected
    )
    text = render_fix_report(result)
    assert "\nFIXED\n" not in text
    assert ("\nNOT CHECKED (7)\n" in text) == (reference is None)
    assert ("\nNOT FIXED\n" in text) == bool(defect)
    if defect:
        assert not result["not_fixed"][0]["new"]
    assert (
        "\nNothing was changed. The output holds the same lines as the input.\nCite: "
        in text
    )
