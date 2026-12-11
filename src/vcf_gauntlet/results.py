"""Render the observation matrix from a completed harness run."""

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .catalogue import Defect, bundled_catalogue

SUCCESS_LABELS = {
    "equals_input": "same as input",
    "equals_base": "clean base",
    "equals_clean_run": "as clean run",
    "core_input": "input variants",
    "core_base": "clean variants",
    "differs": "differs",
    "none": "ok",
}

CORE_DESCRIPTION = (
    "The core fields are CHROM, POS, REF, ALT and each sample’s GT. "
    "Allele order within an unphased genotype is interchangeable."
)
LEGEND = (
    ("same as input", "The output records and contig declarations match the input."),
    ("clean base", "The output matches the clean base."),
    ("as clean run", "The output matches this operation’s output on the clean base."),
    ("input variants", "The core fields of each record match the input in order."),
    ("clean variants", "The core fields of each record match the clean base in order."),
    ("differs", "The output meets none of the matching criteria."),
    ("ok", "The operation exited with code 0 and has no VCF output."),
    ("exit N", "A step exited with the nonzero code N."),
    ("signal N", "Signal N terminated a step."),
    ("timeout", "A step exceeded its time limit."),
    ("(w)", "A kept stderr or report line matched the operation’s warning pattern."),
)
GROUP_TITLES = {
    "nonzero": "Non-zero exit",
    "same": "Same as input",
    "base": "Clean base",
    "other": "Other output",
    "none": "Exit zero without VCF output",
}
GROUP_LABELS = tuple(GROUP_TITLES.values())
GROUP_COUNT_LABELS = (
    "Stopped with an error",
    "Finished, same as the file it was given",
    "Finished, same as the clean file",
    "Finished, other output",
    "Finished, no VCF written",
)
GROUP_DESCRIPTION = (
    "Each row counts operations on one defect file. Non-zero exit includes nonzero exits, "
    "signals and timeouts. Other output includes as clean run, input variants, clean variants and differs."
)


def has_script_report(row: dict[str, Any]) -> bool:
    return bool(row["report_head"]) and any(
        arg.startswith("{tools}/scripts/")
        for step in row["steps"]
        for arg in step["args"]
    )


def cell_label(row: dict[str, object]) -> str:
    status = row["status"]
    if status == "exit0":
        output = str(row["output"])
        if output not in SUCCESS_LABELS:
            raise ValueError(f"unknown output class: {output}")
        label = SUCCESS_LABELS[output]
    elif status == "timeout":
        label = "timeout"
    elif status in ("nonzero", "signal"):
        code = row["exit_code"]
        if not isinstance(code, int):
            raise ValueError(f"{status} requires an integer exit code")
        label = f"signal {abs(code)}" if status == "signal" else f"exit {code}"
    else:
        raise ValueError(f"unknown observation status: {status}")
    return label + (" (w)" if row["warned"] else "")


def _table_row(values: list[str]) -> str:
    cells = []
    for value in values:
        value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        cells.append(value.replace("\\", "\\\\").replace("|", "\\|"))
    return "| " + " | ".join(cells) + " |"


@dataclass(frozen=True)
class Results:
    rows: dict[tuple[str, str], dict[str, Any]]
    files: dict[str, str | None]
    versions: dict[str, str]
    operation_tools: dict[str, str]


def load_results(directory: Path) -> Results:
    """Index one observation per file and operation and validate the full matrix."""
    rows: dict[tuple[str, str], dict[str, Any]] = {}
    files: dict[str, str | None] = {}
    versions: dict[str, str] = {}
    operation_tools: dict[str, str] = {}
    path = directory / "observations.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        file, operation = row["file"], row["operation"]
        if (file, operation) in rows:
            raise ValueError(f"duplicate observation for {file}, {operation}")
        cell_label(row)
        rows[file, operation] = row
        if files.setdefault(file, row["defect_id"]) != row["defect_id"]:
            raise ValueError(f"inconsistent defect ID for {file}")
        tool, version = row["tool"], row["tool_version"]
        if operation_tools.setdefault(operation, tool) != tool:
            raise ValueError(f"inconsistent tool for {operation}")
        if versions.setdefault(tool, version) != version:
            raise ValueError(f"inconsistent tool version for {tool}")
    if not rows:
        raise ValueError(f"no observations in {path}")
    for file in files:
        for operation in operation_tools:
            if (file, operation) not in rows:
                raise ValueError(f"missing observation for {file}, {operation}")
    return Results(
        rows=dict(sorted(rows.items())),
        files=dict(
            sorted(files.items(), key=lambda item: (item[1] is not None, item[0]))
        ),
        versions=dict(sorted(versions.items())),
        operation_tools=dict(sorted(operation_tools.items())),
    )


def write_results(directory: Path, out: Path) -> None:
    """Write one column per operation and one row per corpus VCF."""
    matrix = load_results(directory)
    lines = ["# Results"]
    for tool in matrix.versions:
        columns = [op for op, name in matrix.operation_tools.items() if name == tool]
        lines.extend(
            [
                "",
                f"## {tool}",
                "",
                _table_row(["Corpus file", *columns]),
                _table_row(["---"] * (len(columns) + 1)),
            ]
        )
        for file, defect_id in matrix.files.items():
            lines.append(
                _table_row(
                    [
                        defect_id or file,
                        *(cell_label(matrix.rows[file, op]) for op in columns),
                    ]
                )
            )
    lines.extend(
        [
            "",
            "## Legend",
            "",
            CORE_DESCRIPTION,
            "",
            *(f"* **{label}**: {description}" for label, description in LEGEND),
            "",
            "## Tool versions",
            "",
        ]
    )
    lines.extend(
        f"* **{tool}**: {version}" for tool, version in matrix.versions.items()
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


Counts = tuple[int, int, int, int, int]


def summary_group(row: dict[str, object]) -> str:
    """Return the outcome group shared by the summary table and the overview."""
    if row["status"] != "exit0":
        return "nonzero"
    return {
        "equals_input": "same",
        "equals_base": "base",
        "none": "none",
    }.get(str(row["output"]), "other")


def defect_files(
    matrix: Results, entries: tuple[Defect, ...]
) -> list[tuple[Defect, str]]:
    """Match each catalogue entry to its observed file in stable ID order."""
    by_id: dict[str, str] = {}
    for file, defect_id in matrix.files.items():
        if defect_id is None:
            continue
        if defect_id in by_id:
            raise ValueError(f"multiple observed files for {defect_id}")
        by_id[defect_id] = file
    if sum(value is None for value in matrix.files.values()) != 1:
        raise ValueError("observations must include exactly one clean file")
    defined = {entry.id for entry in entries}
    if defined != by_id.keys():
        raise ValueError(
            f"catalogue and observations differ: missing observations {sorted(defined - by_id.keys())}, "
            f"unknown defect IDs {sorted(by_id.keys() - defined)}"
        )

    return [
        (entry, by_id[entry.id])
        for entry in sorted(entries, key=lambda item: int(item.id[2:]))
    ]


def summary_rows(
    matrix: Results, entries: tuple[Defect, ...]
) -> list[tuple[Defect, Counts]]:
    """Count each operation on each defect once."""
    summary: list[tuple[Defect, Counts]] = []
    for entry, file in defect_files(matrix, entries):
        counts = Counter(
            summary_group(matrix.rows[file, op]) for op in matrix.operation_tools
        )
        summary.append(
            (
                entry,
                (
                    counts["nonzero"],
                    counts["same"],
                    counts["base"],
                    counts["other"],
                    counts["none"],
                ),
            )
        )
    return summary


def write_summary(results: Path, out: Path) -> None:
    """Write the same five operation counts that the site shows for each defect."""
    summary = summary_rows(load_results(results), bundled_catalogue())
    columns = ["ID", "Title", "Category", "spec_validity", *GROUP_LABELS]
    lines = [
        "# Observation summary",
        "",
        GROUP_DESCRIPTION,
        "",
        _table_row(columns),
        _table_row(["---"] * len(columns)),
    ]
    for entry, counts in summary:
        lines.append(
            _table_row(
                [
                    entry.id,
                    entry.title,
                    entry.category,
                    entry.spec_validity,
                    *map(str, counts),
                ]
            )
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
