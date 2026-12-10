"""Read the published SVG independently of its grouping and layout code."""

import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.cli import main
from vcf_gauntlet.overview import render_overview
from vcf_gauntlet.results import load_results

ROOT = Path(__file__).resolve().parents[1]
NS = {"s": "http://www.w3.org/2000/svg"}
LEGEND = {
    "nonzero": "Non-zero exit",
    "same": "Same as input",
    "base": "Clean base",
    "other": "Other output",
    "none": "Exit zero without VCF output",
}


@pytest.fixture(scope="module")
def observations():
    return [
        json.loads(line)
        for line in (ROOT / "results/observations.jsonl").read_bytes().splitlines()
    ]


@pytest.fixture(scope="module")
def svg():
    return ET.parse(ROOT / "docs/overview.svg").getroot()


def test_overview_command_and_committed_bytes(tmp_path):
    paths = (tmp_path / "overview.svg", tmp_path / "subdir" / "again.svg")
    for out in paths:
        assert main(["overview", "--in", str(ROOT / "results"), "--out", str(out)]) == 0
    picture = paths[0].read_bytes()
    assert picture == paths[1].read_bytes() == (ROOT / "docs/overview.svg").read_bytes()
    assert picture.endswith(b"\n") and b"\r" not in picture
    assert not re.search(rb"\b(?:19|20)\d\d[-/]\d{1,2}[-/]\d{1,2}\b", picture)
    assert b"var(--" not in picture and b"url(" not in picture


def test_overview_labels_and_layout(svg, observations):
    width, height = int(svg.get("width")), int(svg.get("height"))
    assert 1000 <= width <= 1300 and 0 < height <= width
    assert svg.get("viewBox") == f"0 0 {width} {height}"
    assert svg.find("s:rect", NS).get("fill") == "#ffffff"
    for node in svg.iter():
        assert node.tag.rsplit("}", 1)[-1] not in {
            "script",
            "a",
            "image",
            "foreignObject",
        }
        assert all(not attr.endswith("href") for attr in node.attrib)
        if node.get("font-size"):
            assert int(node.get("font-size")) >= 11
    texts = [el.text for el in svg.findall(".//s:text", NS)]
    assert "vcf-gauntlet" in texts
    assert "https://mrimis.github.io/vcf-gauntlet/" in texts
    counts = {
        "defects": len({row["defect_id"] for row in observations} - {None}),
        "tools": len({row["tool"] for row in observations}),
        "operations": len({row["operation"] for row in observations}),
        "observations": len(observations),
    }
    assert any(
        __version__ in t and all(f"{n} {key}" in t for key, n in counts.items())
        for t in texts
    )
    tools = sorted({row["tool"] for row in observations})
    assert [
        g.get("data-tool-label") for g in svg.findall(".//s:g[@data-tool-label]", NS)
    ] == tools
    operations = [
        op
        for tool in tools
        for op in sorted({r["operation"] for r in observations if r["tool"] == tool})
    ]
    assert [t for t in texts if t in operations] == operations
    titles = {entry.id: entry.title for entry in bundled_catalogue()}
    titles["base.vcf"] = "Clean base"
    rows = svg.findall(".//s:g[@data-row]", NS)
    assert [row.get("data-row") for row in rows] == [
        "base.vcf",
        *sorted(set(titles) - {"base.vcf"}),
    ]
    shortened = False
    for row in rows:
        file, title = (t.text for t in row.findall("s:text", NS))
        assert file == row.get("data-row")
        assert titles[file] in row.findtext("s:title", namespaces=NS)
        if title.endswith("…"):
            shortened = True
            assert titles[file].startswith(title[:-1] + " ")
        else:
            assert title == titles[file]
    assert shortened


def test_every_cell_and_legend(svg, observations):
    entries = svg.findall(".//s:g[@data-legend-group]", NS)
    legend = {}
    for entry in entries:
        mark, name = [t.text for t in entry.findall("s:text", NS)]
        assert re.fullmatch("[A-Z]", mark)
        assert name == LEGEND[entry.get("data-legend-group")]
        legend[entry.get("data-legend-group")] = (
            mark,
            entry.find("s:rect", NS).get("fill"),
        )
    assert len(entries) == len(legend) == 5
    assert (
        len({mark for mark, _ in legend.values()})
        == len({fill for _, fill in legend.values()})
        == 5
    )
    cells = svg.findall(".//s:g[@data-operation]", NS)
    actual = {}
    for cell in cells:
        group = cell.get("data-group")
        assert (
            cell.findtext("s:text", namespaces=NS),
            cell.find("s:rect", NS).get("fill"),
        ) == legend[group]
        actual[cell.get("data-file"), cell.get("data-operation")] = group
    expected = {}
    for obs in observations:
        if obs["status"] != "exit0":
            group = "nonzero"
        elif obs["output"] == "equals_input":
            group = "same"
        elif obs["output"] == "equals_base":
            group = "base"
        elif obs["output"] == "none":
            group = "none"
        else:
            group = "other"
        expected[obs["file"], obs["operation"]] = group
    assert len(cells) == len(observations)
    assert actual == expected


def test_inline_picture_uses_site_palette_and_accessible_names(svg):
    inline = ET.fromstring(
        render_overview(
            load_results(ROOT / "results"), bundled_catalogue(), inline=True
        )
    )
    assert inline.get("role") == "img"
    for role, tag in (("aria-labelledby", "title"), ("aria-describedby", "desc")):
        element = inline.find(f"s:{tag}", NS)
        assert element.get("id") == inline.get(role) and element.text
    for fixed, themed in zip(svg.iter(), inline.iter(), strict=True):
        assert fixed.tag == themed.tag and fixed.text == themed.text
        for key in ("fill", "stroke"):
            if fixed.get(key, "").startswith("#"):
                assert re.fullmatch(r"var\(--[a-z-]+\)", themed.attrib[key])
        for key in fixed.attrib.keys() - {"fill", "stroke"}:
            assert fixed.attrib[key] == themed.attrib[key]
