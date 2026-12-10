"""Pair each published repair run on a defect with its run on the clean base."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

from .operations import parse_repairs


class RepairDetail(TypedDict):
    record_count: int
    records_vs_base: str
    contigs_vs_base: bool
    final_newline: bool
    identical_to_base: bool


class RepairRow(TypedDict):
    repair: str
    title: str
    tool: str
    tool_version: str
    file: str
    defect_id: str | None
    input_sha256: str
    steps: list[dict[str, object]]
    status: str
    exit_code: int | None
    failed_step: int | None
    output_detail: RepairDetail | None
    equals_base: bool
    stderr_tail: list[str]


@dataclass(frozen=True)
class RepairPair:
    defect_id: str
    on_file: RepairRow
    on_base: RepairRow


def bundled_results_directory() -> Path:
    module = Path(__file__).resolve()
    packaged = module.with_name("_results")
    return packaged if packaged.is_dir() else module.parents[2] / "results"


def load_repairs(directory: Path | None = None) -> tuple[RepairPair, ...]:
    """Read recorded values from JSONL and display them in repair declaration order."""
    bundled = bundled_results_directory()
    definitions = (
        bundled / "repairs.toml"
        if bundled.name == "_results"
        else bundled.parent / "tools" / "repairs.toml"
    )
    repairs = parse_repairs(definitions.read_bytes())
    source = (directory if directory is not None else bundled) / "repairs.jsonl"
    rows: dict[tuple[str, str | None], RepairRow] = {}
    with source.open(encoding="utf-8") as stream:
        for line in stream:
            row: RepairRow = json.loads(line)
            key = (row["repair"], row["defect_id"])
            if key in rows:
                raise ValueError(f"duplicate repair result: {key}")
            rows[key] = row

    pairs = []
    for repair in repairs:
        try:
            base = rows.pop((repair.id, None))
            for defect in repair.defects:
                pairs.append(RepairPair(defect, rows.pop((repair.id, defect)), base))
        except KeyError as exc:
            raise ValueError(f"missing repair result: {exc}") from exc
    if rows:
        raise ValueError(f"unexpected repair result: {next(iter(rows))}")
    return tuple(pairs)
