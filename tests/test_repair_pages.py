"""Cross-check the publication against recorded rows and declaration order."""

import json
import shlex
import shutil
import tomllib
from collections import Counter
from pathlib import Path

import pytest
from test_site import FIXABLE, RESULTS, ROOT, build, page_at, snapshot

from vcf_gauntlet.cli import main


@pytest.fixture(scope="module")
def website(tmp_path_factory):
    return build(tmp_path_factory.mktemp("repair-publication") / "site")


def recorded():
    definitions = tomllib.loads(
        (ROOT / "tools/repairs.toml").read_text(encoding="utf-8")
    )
    rows = [
        json.loads(line)
        for line in (RESULTS / "repairs.jsonl").read_bytes().splitlines()
    ]
    by_key = {(row["repair"], row["defect_id"]): row for row in rows}
    return [
        (defect, by_key[item["id"], defect], by_key[item["id"], None])
        for item in definitions["repair"]
        for defect in item["defects"]
    ]


def result(row):
    if row["status"] != "exit0":
        return row["status"]
    detail = row["output_detail"]
    if detail and detail["identical_to_base"]:
        return "Output equals the clean base, byte for byte"
    if row["equals_base"]:
        return "Output equals the clean base"
    return "Output differs from the clean base"


def text(element):
    return "".join(element.itertext())


def test_defect_repairs_read_both_runs(website):
    all_pairs = recorded()
    catalogue = json.loads((website / "data/catalogue.json").read_bytes())
    for entry in catalogue:
        defect = entry["id"]
        page = page_at(website, "defects/" + defect + ".html")
        sections = list(page.find(".//main"))
        fixer = page.find(".//section[h2='What the fixer does']")
        section = sections[sections.index(fixer) + 1]
        assert section.get("id") == "repairs" and section.findtext("h2") == "Repairs"
        children = list(section)[1:]
        if defect in FIXABLE:
            paragraph, command, *children = children
            assert paragraph.tag == "p"
            assert (
                text(paragraph)
                == "The fixer of vcf-gauntlet gives back the clean base from this file, byte for byte. A test of the project checks that on every change."
            )
            assert command.tag == "pre"
            assert (
                command.findtext("code")
                == f"vcf-gauntlet fix {Path(entry['path']).name} --out fixed.vcf --reference reference.fa"
            )
        opening, *blocks = children
        pairs = [pair for pair in all_pairs if pair[0] == defect]
        assert opening.tag == "p"
        assert text(opening) == (
            "Each command below is a command of another tool. It was run on this file and on the clean base with the pinned tools."
            if pairs
            else "No repair with another tool is recorded for this defect."
        )
        if pairs:
            explanation, *blocks = blocks
            assert explanation.tag == "p"
            assert text(explanation) == (
                "The commands are written for a POSIX shell. A name in braces is a placeholder: "
                "{input} is the VCF file, {reference} is the reference FASTA and {workdir} is the working folder, "
                "where the harness also puts the support files of the corpus."
            )
            assert [code.text for code in explanation.findall("code")] == [
                "{input}",
                "{reference}",
                "{workdir}",
            ]
        for block, (_, row, base) in zip(blocks, pairs, strict=True):
            assert block.get("id") == "repair-" + row["repair"]
            assert block.findtext("h3") == row["title"]
            assert block.findtext("p") == row["tool"] + " · " + row["tool_version"]
            shown, *diagnostics = [pre.text for pre in block.findall("pre/code")]
            assert [shlex.split(line) for line in shown.splitlines()] == [
                step["args"] + ([">", step["stdout"]] if "stdout" in step else [])
                for step in row["steps"]
            ]
            assert diagnostics == (
                ["\n".join(row["stderr_tail"])] if row["stderr_tail"] else []
            )
            assert [
                (item.findtext("dt"), text(item.find("dd")))
                for item in block.findall("dl/div")
            ] == [("On this file", result(row)), ("On the clean base", result(base))]


def test_public_repair_table_summary_and_markdown_agree(website, tmp_path):
    pairs = sorted(recorded(), key=lambda pair: pair[0])
    catalogue = {
        e["id"]: e["title"]
        for e in json.loads((website / "data/catalogue.json").read_bytes())
    }
    counts = Counter(defect for defect, row, _ in pairs if row["equals_base"])
    summary = page_at(website, "index.html").find(".//section[@id='defects']")
    assert summary.findtext("p").endswith(
        "The last column counts the recorded repairs with other tools."
    )
    assert summary.findall(".//thead//th")[-1].text == "Repairs"
    for tr in summary.findall(".//tbody/tr"):
        defect = tr.get("data-defect")
        cell = list(tr)[-1]
        assert int(text(cell)) == counts[defect]
        assert [a.get("href") for a in cell.findall("a")] == (
            [f"defects/{defect}.html#repairs"] if counts[defect] else []
        )

    page = page_at(website, "repairs.html").find(".//main")
    assert page.findtext("h1") == "Repairs with other tools"
    p = page.find("p")
    expected_intro = (
        "A repair is a command of another tool that was run on a defect file and gave back the clean base. "
        "Each line below is one such run with the pinned tools. A result for one file makes no promise for another file. "
        "The fixer of vcf-gauntlet is not in this table. It has its own section on the front page."
    )
    assert text(p) == expected_intro
    assert (p.find("a").text, p.find("a").get("href")) == (
        "its own section",
        "index.html#fix",
    )
    (table,) = page.findall(".//table")
    assert table.findall("thead/tr/th")[4].text == "On the defect file"
    table_rows = table.findall("tbody/tr")
    assert [tr.findtext("th") for tr in table_rows[:5]] == [
        "VG001",
        "VG002",
        "VG003",
        "VG003",
        "VG004",
    ]
    assert table_rows[-1].findtext("th") == "VG023"
    assert table_rows[-1].findtext("td/a") == "Keep one of two equal DP values"
    out = tmp_path / "nested/REPAIRS.md"
    assert main(["repairs", "--in", str(RESULTS), "--out", str(out)]) == 0
    assert out.read_bytes() == (ROOT / "docs/REPAIRS.md").read_bytes()
    site_url = "https://mrimis.github.io/vcf-gauntlet/"
    md_title, md_intro, md_table = out.read_text(encoding="utf-8").strip().split("\n\n")
    assert md_title == "# Repairs with other tools"
    assert md_intro == expected_intro.replace(
        "its own section", f"[its own section]({site_url}index.html#fix)"
    )
    heading, rule, *md_rows = md_table.splitlines()
    assert (
        heading
        == "| " + " | ".join(h.text for h in table.findall("thead/tr/th")) + " |"
    )
    assert rule == "| " + " | ".join(["---"] * 6) + " |"
    for tr, md_row, (defect, row, base) in zip(table_rows, md_rows, pairs, strict=True):
        block = f"defects/{defect}.html#repair-{row['repair']}"
        cells = [text(c) for c in tr]
        assert cells == [
            defect,
            catalogue[defect],
            row["title"],
            row["tool"],
            result(row),
            result(base),
        ]
        assert tr.find("td/a").get("href") == block
        cells[2] = f"[{row['title']}]({site_url}{block})"
        assert md_row == "| " + " | ".join(cells) + " |"


def test_nonzero_repair_with_identical_output_shows_status(tmp_path):
    directory = tmp_path / "results"
    shutil.copytree(RESULTS, directory)
    path = directory / "repairs.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    row = next(
        r
        for r in rows
        if r["defect_id"] == "VG020" and r["repair"] == "awk-final-newline"
    )
    assert row["output_detail"]["identical_to_base"] is True
    row.update(status="nonzero", exit_code=1, failed_step=1, equals_base=False)
    path.write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n"
    )
    site = build(tmp_path / "site", results=directory)
    table = page_at(site, "repairs.html").find(".//table")
    block = "defects/VG020.html#repair-awk-final-newline"
    tr = next(
        tr for tr in table.findall("tbody/tr") if tr.find("td/a").get("href") == block
    )
    status = list(tr)[4].find("span")
    assert (status.text, status.get("data-tone")) == ("nonzero", "nonzero")
    out = tmp_path / "REPAIRS.md"
    assert main(["repairs", "--in", str(directory), "--out", str(out)]) == 0
    md_line = next(
        line for line in out.read_text(encoding="utf-8").splitlines() if block in line
    )
    assert md_line.split(" | ")[4] == "nonzero"


@pytest.mark.parametrize("unrelated", ["repairs.html", "data/repairs.jsonl"])
def test_upgrade_preserves_preexisting_repair_files(website, tmp_path, unrelated):
    old = tmp_path / "site"
    shutil.copytree(website, old)
    index = old / "index.html"
    marker = b'<a href="repairs.html">Repairs with other tools</a>'
    assert marker in index.read_bytes()
    index.write_bytes(index.read_bytes().replace(marker, b""))
    for name in ("repairs.html", "data/repairs.jsonl"):
        (old / name).unlink()
    extra = old / unrelated
    extra.write_bytes(b"unrelated")
    original = snapshot(old)
    assert (
        main(
            [
                "site",
                "--results",
                str(RESULTS),
                "--corpus",
                str(ROOT / "corpus"),
                "--out",
                str(old),
            ]
        )
        != 0
    )
    assert snapshot(old) == original
    extra.unlink()
    assert snapshot(build(old)) == snapshot(website)


def test_site_reads_failure_and_coverage_from_supplied_directory(tmp_path):
    directory = tmp_path / "results"
    shutil.copytree(RESULTS, directory)
    path = directory / "repairs.jsonl"
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    cases = [row for row in rows if row["defect_id"] == "VG006"]
    assert cases
    retained = "\t<diagnostic> & text  "
    for row in cases:
        row.update(
            status="nonzero",
            exit_code=1,
            failed_step=1,
            output_detail=None,
            equals_base=False,
            stderr_tail=[retained],
        )
    path.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8", newline="\n"
    )
    site = build(tmp_path / "site", results=directory)
    page = page_at(site, "defects/VG006.html")
    for row in cases:
        block = page.find(f".//article[@id='repair-{row['repair']}']")
        status = block.find("dl/div/dd/span")
        assert (status.text, status.get("data-tone")) == ("nonzero", "nonzero")
        assert block.findall("pre/code")[-1].text == retained
    index = page_at(site, "index.html")
    cell = list(index.find(".//tr[@data-defect='VG006']"))[-1]
    assert text(cell) == "0" and cell.find("a") is None
    catalogue = json.loads((site / "data/catalogue.json").read_bytes())
    left = {entry["id"] for entry in catalogue if entry["id"] not in FIXABLE}
    covered = left & {row["defect_id"] for row in rows if row["equals_base"]}
    counts = f"For {len(covered)} of the {len(left)} defects that the fixer leaves,"
    assert counts in text(index.find(".//section[@id='fix']"))
    assert counts in text(
        page_at(site, "use.html").find(".//section[h2='Fix what can be fixed']")
    )
