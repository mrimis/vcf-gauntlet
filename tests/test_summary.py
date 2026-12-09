import json
from pathlib import Path

import pytest

from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.results import load_results, summary_rows, write_summary

ROOT = Path(__file__).resolve().parents[1]
OUTCOMES = [
    ("exit0", 0, "equals_input"),
    ("exit0", 0, "equals_base"),
    ("exit0", 0, "equals_clean_run"),
    ("exit0", 0, "core_input"),
    ("exit0", 0, "core_base"),
    ("exit0", 0, "differs"),
    ("exit0", 0, "none"),
    ("nonzero", 1, "none"),
    ("signal", -9, "none"),
    ("timeout", None, "none"),
]


def observations():
    rows = []
    for i, (status, code, output) in enumerate(OUTCOMES):
        for file, defect in [
            ("base.vcf", None),
            ("one.vcf", "VG001"),
            ("two.vcf", "VG002"),
        ]:
            rows.append(
                {
                    "operation": f"operation-{i}",
                    "file": file,
                    "defect_id": defect,
                    "tool": "reader",
                    "tool_version": "reader 1",
                    "warned": i % 2 == 0,
                    "status": status if defect == "VG001" else "exit0",
                    "exit_code": code if defect == "VG001" else 0,
                    "output": output if defect == "VG001" else "none",
                }
            )
    return rows


def load_rows(directory, rows):
    (directory / "observations.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in reversed(rows)), encoding="utf-8"
    )
    return load_results(directory)


def test_summary_buckets_partition_operations(tmp_path):
    matrix = load_rows(tmp_path, observations())
    entries = bundled_catalogue()[:2]
    summary = summary_rows(matrix, entries[::-1])
    assert [(entry.id, counts) for entry, counts in summary] == [
        ("VG001", (3, 1, 1, 4, 1)),
        ("VG002", (0, 0, 0, 0, 10)),
    ]
    assert all(sum(counts) == len(matrix.operation_tools) for _, counts in summary)


def test_missing_or_duplicate_cell_is_rejected(tmp_path):
    rows = observations()
    with pytest.raises(ValueError, match="missing observation"):
        load_rows(tmp_path, rows[1:])
    with pytest.raises(ValueError, match="duplicate observation"):
        load_rows(tmp_path, [*rows, rows[0]])


def test_complete_defect_and_clean_file_coverage(tmp_path):
    rows = observations()
    entries = bundled_catalogue()[:2]
    incomplete = [row for row in rows if row["defect_id"] != "VG002"]
    with pytest.raises(ValueError, match="missing observations.*VG002"):
        summary_rows(load_rows(tmp_path, incomplete), entries)
    with pytest.raises(ValueError, match="unknown defect IDs.*VG002"):
        summary_rows(load_rows(tmp_path, rows), entries[:1])
    duplicate = [
        dict(row, file="second-copy.vcf") for row in rows if row["defect_id"] == "VG002"
    ]
    with pytest.raises(ValueError, match="multiple observed files for VG002"):
        summary_rows(load_rows(tmp_path, [*rows, *duplicate]), entries)
    with pytest.raises(ValueError, match="exactly one clean file"):
        summary_rows(
            load_rows(tmp_path, [row for row in rows if row["defect_id"]]), entries
        )


def test_published_summary_matches_observations(tmp_path):
    generated = tmp_path / "SUMMARY.md"
    write_summary(ROOT / "results", generated)
    assert generated.read_bytes() == (ROOT / "docs" / "SUMMARY.md").read_bytes()
