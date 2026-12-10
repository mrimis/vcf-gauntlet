"""Shared text and Markdown publication for the recorded repair comparisons."""

from collections.abc import Iterable
from html import escape
from pathlib import Path

from .catalogue import FIXABLE_IDS, Defect, bundled_catalogue
from .repair_results import RepairPair, RepairRow, load_repairs

TITLE = "Repairs with other tools"
COLUMNS = ("ID", "Title", "Repair", "Tool", "On the defect file", "On the clean base")
SITE = "https://mrimis.github.io/vcf-gauntlet/"


def introduction(section_link: str) -> str:
    return (
        "A repair is a command of another tool that was run on a defect file and gave back the clean base. "
        "Each line below is one such run with the pinned tools. A result for one file makes no promise for another file. "
        f"The fixer of vcf-gauntlet is not in this table. It has {section_link} on the front page."
    )


def coverage(entries: Iterable[Defect], pairs: tuple[RepairPair, ...]) -> str:
    left = {entry.id for entry in entries} - FIXABLE_IDS
    restored = {pair.defect_id for pair in pairs if pair.on_file["equals_base"]}
    return (
        f"For {len(left & restored)} of the {len(left)} defects that the fixer leaves, the list of repairs holds "
        "a command of another tool that was run on the test file and gave back the clean file."
    )


def result_label(row: RepairRow) -> str:
    if row["status"] != "exit0":
        return row["status"]
    detail = row["output_detail"]
    if detail and detail["identical_to_base"]:
        return "Output equals the clean base, byte for byte"
    if row["equals_base"]:
        return "Output equals the clean base"
    return "Output differs from the clean base"


def table_order(pairs: tuple[RepairPair, ...]) -> list[RepairPair]:
    """Group by defect ID, preserving repair declaration order within each group."""
    return sorted(pairs, key=lambda pair: pair.defect_id)


def block_link(pair: RepairPair) -> str:
    return f"defects/{pair.defect_id}.html#repair-{pair.on_file['repair']}"


def _cell(text: str) -> str:
    value = escape(text, quote=False)
    for char in ("\\", "|", "[", "]", "*", "_", "`"):
        value = value.replace(char, "\\" + char)
    return value


def write_repairs(directory: Path, out: Path) -> None:
    """Render the paired runs by defect ID to a GitHub Markdown table."""
    titles = {entry.id: entry.title for entry in bundled_catalogue()}
    lines = [
        "# " + TITLE,
        "",
        introduction(f"[its own section]({SITE}index.html#fix)"),
        "",
        "| " + " | ".join(COLUMNS) + " |",
        "| " + " | ".join("---" for _ in COLUMNS) + " |",
    ]
    for pair in table_order(load_repairs(directory)):
        row = pair.on_file
        cells = (
            pair.defect_id,
            _cell(titles[pair.defect_id]),
            f"[{_cell(row['title'])}]({SITE}{block_link(pair)})",
            _cell(row["tool"]),
            _cell(result_label(row)),
            _cell(result_label(pair.on_base)),
        )
        lines.append("| " + " | ".join(cells) + " |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
