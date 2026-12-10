"""Render all recorded operations in a self-contained SVG observation matrix."""

from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, indent, tostring

from . import __version__
from .catalogue import Defect, bundled_catalogue
from .results import GROUP_TITLES, Results, defect_files, load_results, summary_group

_WIDE_WIDTH, _WIDE_MARGIN = 1280, 24
_COMPACT_WIDTH, _COMPACT_MARGIN = 348, 8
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
    "nonzero": "#edab9f",
    "same": "#e5f7dc",
    "base": "#96bdfd",
    "differs": "#ffd097",
    "none": "#d2d8e2",
}
# One mark and one fill for each of the five summary groups.
GROUP_SWATCHES = {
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


def _wide_columns(
    header: Element, groups: dict[str, list[str]], grid_left: int, rule: str
) -> tuple[dict[str, tuple[int, int]], int]:
    """Place full tool names in non-overlapping tiers above their operation IDs."""
    count = sum(map(len, groups.values()))
    grid_width = _WIDE_WIDTH - _WIDE_MARGIN - grid_left
    if grid_width // count < 18:
        raise ValueError("Too many operations to fit legible cells in the overview")

    columns: dict[str, tuple[int, int]] = {}
    groups_at = {}
    for tool, ops in groups.items():
        start = len(columns)
        for offset, op in enumerate(ops, start):
            columns[op] = (
                grid_left + offset * grid_width // count,
                grid_left + (offset + 1) * grid_width // count,
            )
        left, right = columns[ops[0]][0], columns[ops[-1]][1]
        groups_at[tool] = (left, right, (left + right) // 2)

    # Build tiers from the brackets upwards. Each label leaves a clear vertical
    # lane for the stems of the groups that still need a higher tier.
    positions: dict[str, tuple[int, int]] = {}
    waiting = list(groups_at)
    tier = 0
    while waiting:
        remaining = []
        stems = [groups_at[tool][2] for tool in waiting]
        left_edge = _WIDE_MARGIN
        for i, tool in enumerate(waiting):
            half = 4 * len(tool)
            stem = stems[i]
            left_limit = max(left_edge, stems[i - 1] + 4 if i else _WIDE_MARGIN)
            right_limit = (
                stems[i + 1] - 4 if i + 1 < len(stems) else _WIDE_WIDTH - _WIDE_MARGIN
            )
            # Keep our stem underneath its label, and six units between labels.
            low = max(left_limit + half, stem - half)
            high = min(right_limit - half, stem + half)
            if low > high:
                remaining.append(tool)
            else:
                center = min(max(stem, low), high)
                positions[tool] = (center, tier)
                left_edge = center + half + 6
        if len(remaining) == len(waiting):
            raise ValueError(
                "Tool labels and connectors do not fit in the wide overview"
            )
        waiting = remaining
        tier += 1

    bracket = 116 + 21 * (tier - 1)
    for tool, (left, right, stem) in groups_at.items():
        center, level = positions[tool]
        y = bracket - 11 - level * 21
        group = SubElement(header, "g", {"data-tool-label": tool})
        _text(
            group,
            center,
            y,
            tool,
            text_anchor="middle",
            font_weight="bold",
            textLength=f"{7.25 * len(tool):g}",
            lengthAdjust="spacingAndGlyphs",
        )
        SubElement(
            group,
            "path",
            d=f"M{left + 2} {bracket + 3}v-3H{right - 2}v3 M{stem} {y + 4}V{bracket}",
            fill="none",
            stroke=rule,
        )

    return columns, bracket


def _compact_columns(
    groups: dict[str, list[str]], grid_left: int
) -> tuple[dict[str, tuple[int, int]], int]:
    """Fit equal-width columns with a five-unit gap between tools."""
    gap = 5
    available = _COMPACT_WIDTH - _COMPACT_MARGIN - grid_left - gap * (len(groups) - 1)
    width = min(15, available // sum(map(len, groups.values())))
    if width < 12:
        raise ValueError(
            "Too many operations to fit legible cells in the compact overview"
        )

    columns: dict[str, tuple[int, int]] = {}
    x = grid_left
    for operations in groups.values():
        if columns:
            x += gap
        for operation in operations:
            columns[operation] = x, x + width
            x += width
    return columns, width


def _headers(
    svg: Element, matrix: Results, grid_left: int, rule: str, compact: bool
) -> tuple[dict[str, tuple[int, int]], int]:
    groups = {
        tool: sorted(op for op, name in matrix.operation_tools.items() if name == tool)
        for tool in sorted(matrix.versions)
    }
    header = SubElement(svg, "g", {"font-family": _MONO, "font-size": "12"})
    if compact:
        columns, width = _compact_columns(groups, grid_left)
        header.set("font-size", str(min(12, width - 1)))
        bracket = 71
    else:
        columns, bracket = _wide_columns(header, groups, grid_left, rule)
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


def _short_title(title: str, limit: int = 64) -> str:
    if len(title) <= limit:
        return title
    end = limit - 1
    while end and not title[end].isspace():
        end -= 1
    return title[:end].rstrip() + "…"


def _caption(
    svg: Element,
    counts: str,
    width: int,
    margin: int,
    colors: dict[str, str],
    compact: bool,
) -> None:
    address = "https://mrimis.github.io/vcf-gauntlet/"
    if compact:
        _text(svg, margin, 23, "vcf-gauntlet", font_size="19", font_weight="bold")
        _text(
            svg,
            width - margin,
            23,
            f"Version {__version__}",
            font_size="12",
            text_anchor="end",
        )
        _text(svg, margin, 44, counts, font_size="12")
        _text(svg, margin, 63, address, font_size="12", fill=colors["subtle"])
        _rect(svg, margin, 71, width - 2 * margin, 1, colors["line"])
    else:
        _text(svg, margin, 42, "vcf-gauntlet", font_size="30", font_weight="bold")
        _text(svg, margin, 70, f"Version {__version__}   ·   {counts}", font_size="16")
        _text(
            svg,
            width - margin,
            42,
            address,
            font_size="15",
            fill=colors["subtle"],
            text_anchor="end",
        )
        _rect(svg, margin, 83, width - 2 * margin, 1, colors["line"])


def _legend(
    svg: Element,
    bottom: int,
    width: int,
    margin: int,
    colors: dict[str, str],
    compact: bool,
) -> None:
    y = bottom + 26
    x = margin
    for index, (key, name) in enumerate(GROUP_TITLES.items()):
        if compact:
            x = margin if index % 2 == 0 else width // 2
            y = bottom + 10 + 26 * (index // 2)
        mark, tone = GROUP_SWATCHES[key]
        group = SubElement(
            svg, "g", {"data-legend-group": key, "font-size": "12" if compact else "14"}
        )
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


def render_overview(
    matrix: Results,
    entries: tuple[Defect, ...],
    *,
    inline: bool = False,
    compact: bool = False,
) -> str:
    """Render the standalone picture or the same picture in the site's theme."""
    defects = defect_files(matrix, entries)
    clean = next(file for file, defect in matrix.files.items() if defect is None)
    rows = [
        (clean, clean, "Clean base"),
        *((file, d.id, d.title) for d, file in defects),
    ]
    width, margin = (
        (_COMPACT_WIDTH, _COMPACT_MARGIN) if compact else (_WIDE_WIDTH, _WIDE_MARGIN)
    )
    edition = "compact" if compact else "wide"
    # Each 12-unit monospace character needs about 7.2 units. Reserve 7.5 plus a gutter.
    title_x = margin + (15 * max(len(label) for _, label, _ in rows) + 1) // 2 + 6
    grid_left = title_x
    if not compact:
        displayed = [_short_title(title) for _, _, title in rows]
        if len(set(displayed)) != len(displayed):
            raise ValueError(
                "Two overview rows have the same displayed title after shortening"
            )
        grid_left += (15 * max(map(len, displayed)) + 1) // 2 + 10
    colors = {k: f"var(--{k})" if inline else color for k, color in _LIGHT.items()}
    svg = Element(
        "svg",
        {
            "xmlns": "http://www.w3.org/2000/svg",
            "class": f"result-overview overview-{edition}",
            "role": "img",
            "aria-labelledby": f"overview-{edition}-title",
            "aria-describedby": f"overview-{edition}-desc",
            "width": str(width),
            "font-family": "system-ui, sans-serif",
            "fill": colors["ink"],
        },
    )
    SubElement(
        svg, "title", id=f"overview-{edition}-title"
    ).text = f"vcf-gauntlet observation overview ({edition})"
    SubElement(svg, "desc", id=f"overview-{edition}-desc").text = (
        "Rows show the clean VCF and each defect. Columns show operations grouped by tool. "
        "Each cell displays a letter for the observed outcome, explained in the legend."
    )
    background = SubElement(svg, "rect", width=str(width), fill=colors["panel"])
    counts = (
        f"{len(defects)} defects · {len(matrix.versions)} tools · "
        f"{len(matrix.operation_tools)} operations · {len(matrix.rows)} observations"
    )
    _caption(svg, counts, width, margin, colors, compact)

    columns, top = _headers(svg, matrix, grid_left, colors["rule"], compact)
    legend_height = 91 if compact else 66
    max_height = 800 if compact else width
    step = min(20 if compact else 26, (max_height - top - legend_height) // len(rows))
    if step < 17:
        raise ValueError("Too many rows to fit legible labels in the overview")
    bottom = top + len(rows) * step
    height = bottom + legend_height
    svg.set("viewBox", f"0 0 {width} {height}")
    svg.set("height", str(height))
    background.set("height", str(height))

    _text(svg, margin, top - 10, "File", font_size="13", font_weight="bold")
    if not compact:
        _text(svg, title_x, top - 10, "Title", font_size="13", font_weight="bold")
    inset = 0 if compact else 1  # Keep a gap between each pair of coloured cells.
    body = SubElement(svg, "g", {"font-family": _MONO, "font-size": "12"})
    for index, (file, label, title) in enumerate(rows):
        y = top + index * step
        midline = y + step // 2 + 4
        group = SubElement(body, "g", {"data-row": label})
        if not compact:
            SubElement(group, "title").text = f"{label} · {title}"
        if index == 0:
            _rect(group, margin - 4, y, grid_left - margin, step - 2, colors["inset"])
        _text(group, margin, midline, label, font_weight="bold")
        if not compact:
            _text(group, title_x, midline, displayed[index])
        _rect(group, margin, y + step - 1, grid_left - margin - 5, 1, colors["line"])
        for op, (left, right) in columns.items():
            outcome = summary_group(matrix.rows[file, op])
            mark, tone = GROUP_SWATCHES[outcome]
            cell = SubElement(
                group,
                "g",
                {"data-file": file, "data-operation": op, "data-group": outcome},
            )
            _rect(
                cell,
                left + inset,
                y,
                right - left - inset - 1,
                step - 2,
                colors[tone],
            )
            _text(
                cell,
                (left + right) // 2,
                midline,
                mark,
                fill=colors["tag-ink"],
                text_anchor="middle",
                font_weight="bold",
            )

    _legend(svg, bottom, width, margin, colors, compact)
    indent(svg)
    return tostring(svg, encoding="unicode") + "\n"


def write_overview(results: Path, out: Path, *, compact: bool = False) -> None:
    picture = render_overview(
        load_results(results), bundled_catalogue(), compact=compact
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(picture, encoding="utf-8", newline="\n")
