"""Render all recorded operations in a self-contained SVG observation matrix."""

from collections.abc import Mapping
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, indent, tostring

from . import __version__
from .catalogue import Defect, bundled_catalogue
from .results import GROUP_TITLES, Results, defect_files, load_results, summary_group

_WIDTH = 1280
_MARGIN = 24
_GRID_LEFT = 398
_MONO = 'ui-monospace, "SFMono-Regular", Consolas, "Liberation Mono", monospace'
# A standalone image has its own paper and inks. The inline figure uses the site's palette.
_LIGHT = {
    "panel": "#ffffff",
    "ink": "#162c2a",
    "subtle": "#455b57",
    "rule": "#36645a",
    "line": "#b7c7bf",
    "inset": "#edf2ec",
    "tag-ink": "#1f302e",
    "nonzero": "#f6cbc5",
    "same": "#c1e7d9",
    "base": "#c7e0f3",
    "differs": "#f5d8b8",
    "none": "#e2e4ed",
}
# One mark and one fill for each of the five summary groups.
_SWATCHES = {
    "nonzero": ("N", "nonzero"),
    "same": ("I", "same"),
    "base": ("B", "base"),
    "other": ("O", "differs"),
    "none": ("Z", "none"),
}


def _text(node: Element, x: int, y: int, value: str, **attrs: str) -> None:
    attributes = {key.replace("_", "-"): val for key, val in attrs.items()}
    SubElement(node, "text", {"x": str(x), "y": str(y), **attributes}).text = value


def _rect(node: Element, x: int, y: int, width: int, height: int, fill: str) -> None:
    SubElement(
        node,
        "rect",
        x=str(x),
        y=str(y),
        width=str(width),
        height=str(height),
        fill=fill,
    )


def _headers(
    svg: Element, matrix: Results, colors: Mapping[str, str]
) -> tuple[dict[str, tuple[int, int]], int]:
    """Place full tool names in non-overlapping tiers above their operation IDs."""
    count = len(matrix.operation_tools)
    grid_width = _WIDTH - _MARGIN - _GRID_LEFT
    if grid_width // count < 18:
        raise ValueError("Too many operations to fit legible cells in the overview")

    header = SubElement(svg, "g", {"font-family": _MONO, "font-size": "12"})
    columns: dict[str, tuple[int, int]] = {}
    labels = []
    # Each occupied tier tracks the right edge of its last tool label.
    right_edges: list[int] = []
    for tool in sorted(matrix.versions):
        ops = sorted(op for op, name in matrix.operation_tools.items() if name == tool)
        start = len(columns)
        left = _GRID_LEFT + start * grid_width // count
        for offset, op in enumerate(ops, start):
            columns[op] = (
                _GRID_LEFT + offset * grid_width // count,
                _GRID_LEFT + (offset + 1) * grid_width // count,
            )
        right = columns[ops[-1]][1]
        half = len(tool) * 4  # 12-unit monospace, with room between adjacent labels.
        if half * 2 > grid_width:
            raise ValueError(f"Tool label is too wide for the overview: {tool}")
        center = min(
            max((left + right) // 2, _GRID_LEFT + half), _WIDTH - _MARGIN - half
        )
        tier = next(
            (i for i, edge in enumerate(right_edges) if edge + 6 <= center - half),
            len(right_edges),
        )
        if tier == len(right_edges):
            right_edges.append(0)
        right_edges[tier] = center + half
        labels.append((tool, left, right, center, tier))

    bracket = 116 + 21 * (len(right_edges) - 1)
    for tool, left, right, center, tier in labels:
        y = bracket - 11 - tier * 21
        group = SubElement(header, "g", {"data-tool-label": tool})
        _text(group, center, y, tool, text_anchor="middle", font_weight="bold")
        SubElement(
            group,
            "path",
            d=f"M{left + 2} {bracket + 3}v-3H{right - 2}v3 M{center} {y + 4}V{bracket}",
            fill="none",
            stroke=colors["rule"],
        )

    # Reserve one monospaced character width per character after rotating the ID.
    baseline = bracket + 16 + 8 * max(map(len, columns))
    for op, (left, right) in columns.items():
        _text(
            header,
            0,
            0,
            op,
            transform=f"translate({(left + right) // 2} {baseline}) rotate(-90)",
            dominant_baseline="central",
        )
    return columns, baseline + 13


def _short_title(title: str, limit: int) -> str:
    if len(title) <= limit:
        return title
    end = limit - 1
    while end and not title[end].isspace():
        end -= 1
    return title[:end].rstrip() + "…"


def render_overview(
    matrix: Results, entries: tuple[Defect, ...], *, inline: bool = False
) -> str:
    """Render the standalone picture or the same picture in the site's theme."""
    defects = defect_files(matrix, entries)
    clean = next(file for file, defect in matrix.files.items() if defect is None)
    rows = [
        (clean, clean, "Clean base"),
        *((file, d.id, d.title) for d, file in defects),
    ]
    colors = {k: f"var(--{k})" if inline else color for k, color in _LIGHT.items()}
    svg = Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "class": "result-overview",
            "role": "img",
            "aria-labelledby": "overview-title",
            "aria-describedby": "overview-desc",
            "width": str(_WIDTH),
            "font-family": "system-ui, sans-serif",
            "fill": colors["ink"],
        },
    )
    SubElement(
        svg, "title", id="overview-title"
    ).text = "vcf-gauntlet observation overview"
    SubElement(svg, "desc", id="overview-desc").text = (
        "Rows show the clean VCF and each defect. Columns show operations grouped by tool. "
        "Each cell displays a letter for the observed outcome, explained in the legend."
    )
    background = SubElement(svg, "rect", width=str(_WIDTH), fill=colors["panel"])
    _text(svg, _MARGIN, 42, "vcf-gauntlet", font_size="30", font_weight="bold")
    _text(
        svg,
        _MARGIN,
        70,
        (
            f"Version {__version__}   ·   {len(defects)} defects   ·   {len(matrix.versions)} tools"
            f"   ·   {len(matrix.operation_tools)} operations   ·   {len(matrix.rows)} observations"
        ),
        font_size="16",
    )
    _text(
        svg,
        _WIDTH - _MARGIN,
        42,
        "https://mrimis.github.io/vcf-gauntlet/",
        font_size="15",
        fill=colors["subtle"],
        text_anchor="end",
    )
    _rect(svg, _MARGIN, 83, _WIDTH - 2 * _MARGIN, 1, colors["line"])

    columns, top = _headers(svg, matrix, colors)
    step = min(26, (_WIDTH - top - 66) // len(rows))
    if step < 17:
        raise ValueError("Too many rows to fit legible labels in the overview")
    bottom = top + len(rows) * step
    height = bottom + 66
    svg.set("viewBox", f"0 0 {_WIDTH} {height}")
    svg.set("height", str(height))
    background.set("height", str(height))

    _text(svg, _MARGIN, top - 10, "File", font_size="13", font_weight="bold")
    title_x = 99
    _text(svg, title_x, top - 10, "Title", font_size="13", font_weight="bold")
    # At size 12, each monospace character occupies approximately 7.2 units.
    title_width = (_GRID_LEFT - title_x - 10) // 8
    body = SubElement(svg, "g", {"font-family": _MONO, "font-size": "12"})
    for index, (file, label, title) in enumerate(rows):
        y = top + index * step
        midline = y + step // 2 + 4
        group = SubElement(body, "g", {"data-row": label})
        SubElement(group, "title").text = f"{label} · {title}"
        if index == 0:
            _rect(
                group, _MARGIN - 4, y, _GRID_LEFT - _MARGIN, step - 2, colors["inset"]
            )
        _text(group, _MARGIN, midline, label, font_weight="bold")
        _text(group, title_x, midline, _short_title(title, title_width))
        _rect(group, _MARGIN, y + step - 1, _GRID_LEFT - _MARGIN - 5, 1, colors["line"])
        for op, (left, right) in columns.items():
            outcome = summary_group(matrix.rows[file, op])
            mark, tone = _SWATCHES[outcome]
            cell = SubElement(
                group,
                "g",
                {"data-file": file, "data-operation": op, "data-group": outcome},
            )
            _rect(cell, left + 1, y, right - left - 2, step - 2, colors[tone])
            _text(
                cell,
                (left + right) // 2,
                midline,
                mark,
                fill=colors["tag-ink"],
                text_anchor="middle",
                font_weight="bold",
            )

    y = bottom + 26
    x = _MARGIN
    for key, name in GROUP_TITLES.items():
        mark, tone = _SWATCHES[key]
        group = SubElement(svg, "g", {"data-legend-group": key, "font-size": "14"})
        _rect(group, x, y, 25, 23, colors[tone])
        _text(
            group,
            x + 12,
            y + 16,
            mark,
            fill=colors["tag-ink"],
            text_anchor="middle",
            font_weight="bold",
        )
        _text(group, x + 33, y + 16, name)
        x += 62 + 9 * len(name)
    indent(svg)
    return tostring(svg, encoding="unicode") + "\n"


def write_overview(results: Path, out: Path) -> None:
    picture = render_overview(load_results(results), bundled_catalogue())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(picture, encoding="utf-8", newline="\n")
