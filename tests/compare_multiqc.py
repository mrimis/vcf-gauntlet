"""Check that MultiQC read every row and every cell of vcf-gauntlet table files."""

import csv
import json
import sys
from pathlib import Path


def short_name(name: str) -> str:
    """Return a VCF file name as MultiQC shortens it by default."""
    for ending in (".vcf.gz", ".vcf.bgz", ".vcf"):
        if name.endswith(ending):
            return name[: -len(ending)]
    return name


def same_cell(wrote: object, read: str) -> bool:
    if wrote is None:
        return read == ""
    if isinstance(wrote, str):
        return read == wrote
    try:
        return float(read) == wrote
    except ValueError:
        return False


def main(arguments: list[str]) -> int:
    full_names = "--fullnames" in arguments
    paths = [Path(item) for item in arguments if item != "--fullnames"]
    if len(paths) < 2:
        print("usage: compare_multiqc.py [--fullnames] TABLE WRITTEN [WRITTEN ...]")
        return 2
    with paths[0].open(encoding="utf-8", newline="") as handle:
        rows = {row["Sample"]: row for row in csv.DictReader(handle, delimiter="\t")}
    expected: dict[str, dict[str, object]] = {}
    columns: list[str] = []
    for path in paths[1:]:
        table = json.loads(path.read_text(encoding="utf-8"))
        columns = list(table["headers"])
        for name, cells in table["data"].items():
            expected[name if full_names else short_name(name)] = cells
    problems = []
    if sorted(rows) != sorted(expected):
        problems.append(f"rows differ: {sorted(set(rows) ^ set(expected))}")
    for name, cells in expected.items():
        row = rows.get(name, {})
        for column in columns:
            wrote, read = cells.get(column), row.get(column, "")
            if not same_cell(wrote, read):
                problems.append(f"{name} {column}: wrote {wrote!r}, read {read!r}")
    for problem in problems:
        print(problem)
    print(f"{len(expected)} rows, {len(columns)} columns, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
