"""Read the published SVG independently of its grouping and layout code."""

import json
import re
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.cli import main
from vcf_gauntlet.overview import _LIGHT, render_overview
from vcf_gauntlet.results import Results, load_results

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


@pytest.fixture(scope="module", params=[False, True], ids=["wide", "compact"])
def compact(request):
    return request.param


@pytest.fixture(scope="module")
def svg(compact):
    if compact:
        return ET.fromstring(
            render_overview(
                load_results(ROOT / "results"), bundled_catalogue(), compact=True
            )
        )
    return ET.parse(ROOT / "docs/overview.svg").getroot()


def test_overview_command_and_committed_bytes(tmp_path, compact):
    paths = (tmp_path / "overview.svg", tmp_path / "subdir" / "again.svg")
    for out in paths:
        args = ["overview", "--in", str(ROOT / "results"), "--out", str(out)]
        if compact:
            args.append("--compact")
        assert main(args) == 0
    picture = paths[0].read_bytes()
    assert picture == paths[1].read_bytes()
    if not compact:
        assert picture == (ROOT / "docs/overview.svg").read_bytes()
    assert picture.endswith(b"\n") and b"\r" not in picture
    assert not re.search(rb"\b(?:19|20)\d\d[-/]\d{1,2}[-/]\d{1,2}\b", picture)
    assert b"var(--" not in picture and b"url(" not in picture


def test_overview_labels_and_layout(svg, compact, observations):
    width, height = int(svg.get("width")), int(svg.get("height"))
    if compact:
        assert 0 < width <= 360 and 0 < height <= 800
    else:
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
    assert any(f"Version {__version__}" in text for text in texts)
    assert all(any(f"{n} {key}" in text for text in texts) for key, n in counts.items())
    tools = sorted({row["tool"] for row in observations})
    assert [
        g.get("data-tool-label") for g in svg.findall(".//s:g[@data-tool-label]", NS)
    ] == ([] if compact else tools)
    if compact:
        assert set(texts).isdisjoint(tools)
    operations = [
        op
        for tool in tools
        for op in sorted({r["operation"] for r in observations if r["tool"] == tool})
    ]
    assert [t for t in texts if t in operations] == operations
    headers = [t for t in svg.findall(".//s:text", NS) if t.text in operations]
    assert all(t.get("transform", "").endswith("rotate(-90)") for t in headers)
    titles = {entry.id: entry.title for entry in bundled_catalogue()}
    titles["base.vcf"] = "Clean base"
    rows = svg.findall(".//s:g[@data-row]", NS)
    assert [row.get("data-row") for row in rows] == [
        "base.vcf",
        *sorted(set(titles) - {"base.vcf"}),
    ]
    for row in rows:
        labels = [node.text for node in row.findall("s:text", NS)]
        file = row.get("data-row")
        if compact:
            assert labels == [file]
            assert row.find("s:title", NS) is None
        else:
            assert labels == [file, titles[file]]
            assert not labels[1].endswith("…")
            assert titles[file] in row.findtext("s:title", namespaces=NS)
    if compact:
        coordinates = [
            (
                cell.get("data-operation"),
                int(cell.find("s:rect", NS).get("x")),
                int(cell.find("s:rect", NS).get("width")),
            )
            for cell in rows[0].findall("s:g", NS)
        ]
        tools_by_op = {row["operation"]: row["tool"] for row in observations}
        gaps = {True: [], False: []}
        for (op, x, w), (following, next_x, _) in zip(coordinates, coordinates[1:]):
            gaps[tools_by_op[op] == tools_by_op[following]].append(next_x - x - w)
        assert min(gaps[False]) > max(gaps[True]) >= 0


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


def test_inline_picture_uses_site_palette_and_accessible_names(svg, compact):
    inline = ET.fromstring(
        render_overview(
            load_results(ROOT / "results"),
            bundled_catalogue(),
            inline=True,
            compact=compact,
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


def relative_luminance(hex_color):
    # https://www.w3.org/TR/WCAG22/#dfn-relative-luminance
    srgb = (byte / 255 for byte in bytes.fromhex(hex_color[1:]))
    red, green, blue = (
        c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def test_five_result_fills_match_standalone_and_contrast_with_letters():
    css = (ROOT / "src/vcf_gauntlet/site.css").read_text(encoding="utf-8")
    light, dark = css.split("@media (prefers-color-scheme: dark)", maxsplit=1)
    for mode, stylesheet in (("light", light), ("dark", dark)):
        root = re.search(r":root\s*\{([^}]*)\}", stylesheet)
        assert root
        colors = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6});", root[1]))
        ink = relative_luminance(colors["tag-ink"])
        for group in ("same", "nonzero", "none", "base", "differs"):
            if mode == "light":
                assert colors[group] == _LIGHT[group]
            darker, lighter = sorted((ink, relative_luminance(colors[group])))
            # https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio
            ratio = (lighter + 0.05) / (darker + 0.05)
            assert ratio >= 7, (mode, group, ratio)


def test_wide_titles_at_word_boundary_and_collision():
    matrix = load_results(ROOT / "results")
    entries = list(bundled_catalogue())
    prefix = "A title with several words " * 2
    exact = prefix + "x" * (64 - len(prefix))
    entries[0] = replace(entries[0], title=exact)
    entries[1] = replace(entries[1], title=prefix + "another word at the end")
    picture = ET.fromstring(render_overview(matrix, tuple(entries)))
    titles = {
        g.get("data-row"): g.findall("s:text", NS)[1].text
        for g in picture.findall(".//s:g[@data-row]", NS)
    }
    assert titles[entries[0].id] == exact
    assert titles[entries[1].id] == prefix + "another…"
    entries[0] = replace(
        entries[0], title=prefix + "another word with a different ending"
    )
    with pytest.raises(ValueError, match="same displayed title"):
        render_overview(matrix, tuple(entries))


def single_file_matrix(ops):
    return Results(
        rows={("base.vcf", op): {"status": "exit0", "output": "none"} for op in ops},
        files={"base.vcf": None},
        versions={tool: "1" for tool in ops.values()},
        operation_tools=ops,
    )


@pytest.mark.parametrize(("count", "width"), [(14, 15), (15, 14), (16, 13), (17, 12)])
def test_compact_columns_use_the_largest_width_that_fits(count, width):
    ops = {f"op-{i}": f"tool-{i % 11}" for i in range(count)}
    matrix = single_file_matrix(ops)
    svg = ET.fromstring(render_overview(matrix, (), compact=True))
    header = svg.find("s:g", NS)
    assert {node.text for node in header.findall("s:text", NS)} == set(ops)
    assert int(header.get("font-size")) == min(width - 1, 12)

    cells = svg.findall(".//s:g[@data-operation]/s:rect", NS)
    assert len(cells) == count
    # Each cell has one unit of background between its fill and the next column.
    assert {int(cell.get("width")) + 1 for cell in cells} == {width}
    grid_end = int(cells[-1].get("x")) + width
    assert grid_end <= 340


@pytest.mark.parametrize(("compact", "count"), [(False, 100), (True, 23)])
def test_overview_rejects_operations_that_do_not_fit(compact, count):
    matrix = single_file_matrix({f"op-{i}": "tool" for i in range(count)})
    with pytest.raises(ValueError, match="Too many operations"):
        render_overview(matrix, (), compact=compact)


def test_wide_connector_clearance_from_other_tool_labels():
    svg = ET.parse(ROOT / "docs/overview.svg").getroot()
    boxes = {}
    connectors = {}
    for header in svg.iterfind(".//s:g", NS):
        for group in header.findall("s:g[@data-tool-label]", NS):
            node = group.find("s:text", NS)
            tool = node.text
            x, y = float(node.get("x")), float(node.get("y"))
            size = float(header.get("font-size"))
            width = float(node.get("textLength", len(tool) * size * 0.6))
            assert node.get("text-anchor") == "middle"
            boxes[tool] = (x - width / 2, y - size, x + width / 2, y + size / 3)
            path = group.find("s:path", NS)
            coords = re.fullmatch(
                r"M(\d+) (\d+)v(-?\d+)H(\d+)v(-?\d+) M(\d+) (\d+)V(\d+)", path.get("d")
            )
            assert coords
            left, tip, up, right, down, stem, top, end = map(float, coords.groups())
            bracket = tip + up
            connectors[tool] = [
                (left, tip, left, bracket),
                (left, bracket, right, bracket),
                (right, bracket, right, bracket + down),
                (stem, top, stem, end),
            ]

    assert len(boxes) > 1
    for tool, segments in connectors.items():
        for other, (left, top, right, bottom) in boxes.items():
            if tool == other:
                continue
            for x1, y1, x2, y2 in segments:
                # The stroke extends half a unit beyond its centre line.
                dx = max(0, left - max(x1, x2), min(x1, x2) - right)
                dy = max(0, top - max(y1, y2), min(y1, y2) - bottom)
                assert dx**2 + dy**2 >= 3.5**2, (tool, other, (x1, y1, x2, y2))
