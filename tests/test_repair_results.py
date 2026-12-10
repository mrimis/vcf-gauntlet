"""Check the committed repair artifact against its inputs and comparison fields."""

import hashlib
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def json_lines(name):
    return [json.loads(line) for line in (RESULTS / name).read_bytes().splitlines()]


def test_published_repairs_match_configuration_and_corpus():
    config = ROOT / "tools/repairs.toml"
    document = tomllib.loads(config.read_text(encoding="utf-8"))
    definitions = {item["id"]: item for item in document["repair"]}
    manifest = json.loads((ROOT / "corpus/manifest.json").read_bytes())
    files = {
        item["defect_id"]: item
        for item in manifest["files"]
        if item["path"].endswith(".vcf")
    }
    expected = {
        (name, files[defect]["path"])
        for name, definition in definitions.items()
        for defect in [None, *definition["defects"]]
    }
    rows = json_lines("repairs.jsonl")
    assert [(row["repair"], row["file"]) for row in rows] == sorted(expected)
    for row in rows:
        assert list(row) == [
            "repair",
            "title",
            "tool",
            "tool_version",
            "file",
            "defect_id",
            "input_sha256",
            "steps",
            "status",
            "exit_code",
            "failed_step",
            "output_detail",
            "equals_base",
            "stderr_tail",
        ]
        definition = definitions[row["repair"]]
        for key in ("title", "tool", "steps"):
            assert row[key] == definition[key]
        artifact = files[row["defect_id"]]
        assert (row["file"], row["input_sha256"]) == (
            artifact["path"],
            artifact["sha256"],
        )
        detail = row["output_detail"]
        if detail is not None:
            assert list(detail) == [
                "record_count",
                "records_vs_base",
                "contigs_vs_base",
                "final_newline",
                "identical_to_base",
            ]
        matches = (
            row["status"] == "exit0"
            and detail is not None
            and detail["records_vs_base"] in {"identical", "equivalent"}
            and detail["contigs_vs_base"] is True
            and detail["final_newline"] is True
        )
        assert row["equals_base"] is matches

    catalogue = [
        tomllib.loads(path.read_text(encoding="utf-8"))
        for path in (ROOT / "catalogue/defects").glob("*.toml")
    ]
    matched = {r["defect_id"] for r in rows if r["defect_id"] and r["equals_base"]}
    assert matched == {d["id"] for d in catalogue if d["repairable"] == "yes"}
    assert all(row["defect_id"] not in {"VG011", "VG022"} for row in rows)


def test_reviewed_repair_results():
    rows = json_lines("repairs.jsonl")
    on_base = [r for r in rows if r["defect_id"] is None]
    on_defects = [r for r in rows if r["defect_id"] is not None]
    assert len(on_base) == 20 and len(on_defects) == 26
    assert all(r["status"] == "exit0" and r["exit_code"] == 0 for r in rows)
    assert all(r["equals_base"] for r in on_defects)
    assert {r["repair"] for r in on_base if not r["equals_base"]} == {
        "awk-chrom-add-chr",
        "awk-shift-pos-chr3",
    }
    for r in rows:
        expected = "identical" if r["equals_base"] else "different"
        if (r["repair"], r["defect_id"]) == ("bcftools-norm-check-ref-s", "VG005"):
            expected = "equivalent"
        assert r["output_detail"]["records_vs_base"] == expected

    assert {
        r["repair"] for r in on_base if r["output_detail"]["identical_to_base"]
    } == {
        "bcftools-reheader-fai",
        "awk-strip-cr",
        "awk-drop-repeated-records",
        "vcftools-recode",
        "awk-uppercase-alleles",
        "awk-final-newline",
        "awk-dates-to-genotypes",
        "awk-keep-one-dp-value",
    }
    assert {
        (r["repair"], r["defect_id"])
        for r in on_defects
        if r["output_detail"]["identical_to_base"]
    } == {
        ("bcftools-reheader-fai", "VG010"),
        ("awk-strip-cr", "VG008"),
        ("awk-chrom-add-chr", "VG009"),
        ("awk-drop-repeated-records", "VG013"),
        ("awk-shift-pos-chr3", "VG015"),
        ("vcftools-recode", "VG019"),
        ("awk-uppercase-alleles", "VG019"),
        ("awk-final-newline", "VG020"),
        ("awk-dates-to-genotypes", "VG021"),
        ("awk-keep-one-dp-value", "VG023"),
    }


def test_recorded_repair_and_observation_versions():
    env = json.loads((RESULTS / "environment.json").read_bytes())
    repairs = (ROOT / "tools/repairs.toml").read_bytes()
    assert env["repairs_sha256"] == hashlib.sha256(repairs).hexdigest()
    rows = json_lines("repairs.jsonl")
    assert set(env["repair_tool_versions"]) == {r["tool"] for r in rows}
    for r in rows:
        assert env["repair_tool_versions"][r["tool"]] == r["tool_version"]
    assert env["repair_tool_versions"]["awk"].startswith("GNU Awk 5.4.2")

    release_operations = {
        "bcftools-norm",
        "bcftools-norm-join",
        "bcftools-sort",
        "bcftools-view",
        "cyvcf2-roundtrip",
        "ebi-assembly-checker",
        "ebi-vcf-validator",
        "gatk-index",
        "gatk-select",
        "gatk-sortvcf",
        "gatk-validate",
        "htslib-bgzip-tabix",
        "plink2-export",
        "pysam-roundtrip",
        "vcftools-recode",
    }
    with (RESULTS / "observations.jsonl").open("rb") as stream:
        release_defects = {None, *(f"VG{i:03}" for i in range(1, 21))}
        release_rows = b"".join(
            line
            for line in stream
            if (row := json.loads(line))["operation"] in release_operations
            and row["defect_id"] in release_defects
        )
    assert hashlib.sha256(release_rows).hexdigest() == (
        "7a5d4d56b9be2d071a874ed600bbf08ce05271f29d53bfc0694e1976d27e358d"
    )
    assert env["tool_versions"] == {
        r["tool"]: r["tool_version"] for r in json_lines("observations.jsonl")
    }


def test_every_operation_covers_the_corpus():
    manifest = json.loads((ROOT / "corpus/manifest.json").read_bytes())
    expected = sorted(
        (entry["path"], entry["defect_id"])
        for entry in manifest["files"]
        if entry["path"].endswith(".vcf")
    )
    assert len(expected) == 24
    rows = json_lines("observations.jsonl")
    operations = tomllib.loads(
        (ROOT / "tools/operations.toml").read_text(encoding="utf-8")
    )
    names = {op["id"] for op in operations["operation"]}
    assert {row["operation"] for row in rows} == names
    for operation in names:
        actual = [
            (row["file"], row["defect_id"])
            for row in rows
            if row["operation"] == operation
        ]
        assert sorted(actual) == expected
