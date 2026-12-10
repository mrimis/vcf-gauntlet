"""Cross-check the publication against recorded rows and declaration order."""

import json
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


def command_lines(steps):
    def literal(argument):
        return '"' + argument + '"' if any(c.isspace() for c in argument) else argument

    return "\n".join(
        " ".join(map(literal, step["args"]))
        + (" > " + literal(step["stdout"]) if step.get("stdout") else "")
        for step in steps
    )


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
        for block, (_, row, base) in zip(blocks, pairs, strict=True):
            assert block.get("id") == "repair-" + row["repair"]
            assert block.findtext("h3") == row["title"]
            assert block.findtext("p") == row["tool"] + " · " + row["tool_version"]
            assert [pre.text for pre in block.findall("pre/code")] == [
                command_lines(row["steps"]),
                *(["\n".join(row["stderr_tail"])] if row["stderr_tail"] else []),
            ]
            assert [
                (item.findtext("dt"), text(item.find("dd")))
                for item in block.findall("dl/div")
            ] == [("On this file", result(row)), ("On the clean base", result(base))]


def test_public_repair_table_summary_and_markdown_agree(website, tmp_path):
    pairs = recorded()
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
    for tr, md_row, (defect, row, base) in zip(
        table.findall("tbody/tr"), md_rows, pairs, strict=True
    ):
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
