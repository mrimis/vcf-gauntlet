"""Check the CLI against the reviewed files and the individual counting rules."""

import gzip
import json
import socket
import tomllib
from collections import defaultdict
from pathlib import Path

import pytest

from vcf_gauntlet.checker import scan
from vcf_gauntlet.cli import main

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
REFERENCE = CORPUS / "reference.fa"
COUNTS = dict(
    zip(
        (f"VG{i:03}" for i in range(1, 24)),
        (5, 1, 2, 1, 1, 1, 3, 70, 60, 5, 60, 2, 1, 1, 1, 2, 2, 1, 1, 1, 40, 1, 1),
        strict=True,
    )
)
REFERENCE_IDS = {"VG001", "VG003", "VG005", "VG006", "VG010", "VG014", "VG015"}
UNAVAILABLE = {
    "VG001": {"VG003", "VG005", "VG006", "VG010", "VG014", "VG015"},
    "VG002": {"VG010"},
    "VG009": {"VG005", "VG006", "VG014", "VG015"},
}
VALUE_EVIDENCE = {
    "VG021": [
        "Line 12: chr1:292, sample S2: 2-Jan.",
        "Line 13: chr1:466, sample S1: 1-Jan.",
        "Line 16: chr1:1204, sample S3: 1-Jan.",
        "Line 18: chr1:1930, sample S3: 1-Jan.",
        "Line 19: chr1:2276, sample S1: 1-Jan.",
    ],
    "VG022": ["Line 31: chr2:122, sample S1: 0/2. The record has 1 ALT allele."],
    "VG023": ["Line 12: chr1:292 INFO DP has 2 values. Its ##INFO line says Number=1."],
}


def check_with_json(tmp_path, capsys, file, reference):
    out = tmp_path / "report.json"
    args = ["check", str(file), "--json", str(out)]
    if reference is not None:
        args.extend(("--reference", str(reference)))
    status = main(args)
    console = capsys.readouterr()
    assert not console.err
    return status, json.loads(out.read_bytes()), console.out


@pytest.mark.parametrize(
    "name", ["base.vcf", *sorted(p.name for p in (CORPUS / "defects").glob("*.vcf"))]
)
@pytest.mark.parametrize(
    "with_ref", [False, True], ids=["without-reference", "with-reference"]
)
def test_reviewed_corpus(name, with_ref, tmp_path, capsys, successful_repairs):
    defect = name.split("-", 1)[0] if name != "base.vcf" else None
    file = CORPUS / "defects" / name if defect else CORPUS / name
    rc, data, console = check_with_json(
        tmp_path, capsys, file, REFERENCE if with_ref else None
    )
    assert list(data) == [
        "tool",
        "version",
        "file",
        "reference",
        "records",
        "samples",
        "unreadable_lines",
        "found",
        "defects",
        "recorded_with",
        "citation",
    ]
    assert [d["id"] for d in data["defects"]] == list(COUNTS)
    missing = UNAVAILABLE.get(defect, set()) if with_ref else REFERENCE_IDS
    if defect == "VG011":
        missing = missing | {"VG023"}
    assert {d["id"] for d in data["defects"] if d["status"] == "not_checked"} == missing
    found = {d["id"]: d["count"] for d in data["defects"] if d["status"] == "found"}
    expected = {defect: COUNTS[defect]} if defect and defect not in missing else {}
    assert found == expected
    assert rc == int(bool(expected)) and data["found"] == len(expected)
    assert data["file"] == file.name and data["reference"] == (
        "reference.fa" if with_ref else None
    )
    assert data["samples"] == 3 and data["unreadable_lines"] == 0
    assert data["records"] == sum(
        not line.startswith(b"#") for line in file.read_bytes().splitlines()
    )
    env = json.loads((ROOT / "results/environment.json").read_bytes())["tool_versions"]
    assert data["recorded_with"] == list(env.values())
    observed = [
        json.loads(line)
        for line in (ROOT / "results/observations.jsonl").read_bytes().splitlines()
    ]
    for d in data["defects"]:
        assert list(d) == [
            "id",
            "title",
            "spec_validity",
            "status",
            "reason",
            "count",
            "unit",
            "evidence",
            "url",
            "recorded",
            "fixable",
            "fix",
            "repairs",
        ]
        expected_repairs = successful_repairs[d["id"]]
        assert d["repairs"] == expected_repairs
        assert all(list(repair) == ["id", "title", "tool"] for repair in d["repairs"])
        if d["status"] == "found":
            names = "; ".join(f"{r['title']} ({r['tool']})" for r in expected_repairs)
            assert (
                f"  Fix: {d['fix']}\n"
                f"  Repairs recorded for the test file: {names or 'none'}\n"
                f"  More: {d['url']}\n"
            ) in console
        assert 0 <= len(d["evidence"]) <= 5
        assert bool(d["evidence"]) == bool(d["count"])
        assert bool(d["reason"]) == (d["status"] == "not_checked")
        if d["id"] in missing:
            if d["id"] == "VG023":
                why = "no INFO field with a declared number of values could be compared"
            elif not with_ref:
                why = "needs a reference"
            elif d["id"] == "VG003":
                why = "the file and the reference share fewer than two contig names"
            elif d["id"] == "VG010":
                why = "no ##contig line with a length names a contig of the reference"
            else:
                why = "no record could be compared with the reference"
            assert d["reason"] == why
        if d["id"] in VALUE_EVIDENCE:
            assert d["unit"] == ("records" if d["id"] == "VG023" else "genotypes")
            assert d["evidence"] == (
                VALUE_EVIDENCE[defect] if d["id"] == defect else []
            )
            assert not d["fixable"]
        buckets = {k: [] for k in ("nonzero", "same", "base", "other", "none")}
        for row in observed:
            if row["defect_id"] != d["id"]:
                continue
            k = (
                "nonzero"
                if row["status"] != "exit0"
                else {
                    "equals_input": "same",
                    "equals_base": "base",
                    "none": "none",
                }.get(row["output"], "other")
            )
            buckets[k].append(row["operation"])
        assert d["recorded"] == buckets and list(d["recorded"]) == list(buckets)
    assert console.startswith("vcf-gauntlet check, version ")
    assert ("\nFOUND\n" in console) == bool(found)


@pytest.fixture(scope="module")
def successful_repairs():
    definitions = tomllib.loads(
        (ROOT / "tools/repairs.toml").read_text(encoding="utf-8")
    )
    order = {r["id"]: i for i, r in enumerate(definitions["repair"])}
    runs = [
        json.loads(line)
        for line in (ROOT / "results/repairs.jsonl").read_bytes().splitlines()
    ]
    matches = defaultdict(list)
    for run in sorted(runs, key=lambda r: order[r["repair"]]):
        if run["defect_id"] and run["equals_base"]:
            matches[run["defect_id"]].append(
                {"id": run["repair"], "title": run["title"], "tool": run["tool"]}
            )
    return matches


def vcf(tmp, variants, contig="x"):
    lines = [
        "##fileformat=VCFv4.2",
        f"##contig=<ID={contig},length=12>",
        '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1",
    ]
    for pos, ref, alt, gt in variants:
        lines.append(f"{contig}\t{pos}\t.\t{ref}\t{alt}\t.\tPASS\t.\tGT\t{gt}")
    path = tmp / "test.data"
    path.write_bytes(("\n".join(lines) + "\n").encode())
    return path


def fasta(tmp, seq="ACGTACGTACGT"):
    p = tmp / "genome.fa"
    # Wrapped CRLF sequence and a descriptive FASTA header exercise byte offsets.
    header = b">x reference\r\n"
    p.write_bytes(
        header
        + b"\r\n".join(seq[i : i + 4].encode() for i in range(0, len(seq), 4))
        + b"\r\n"
    )
    (tmp / "genome.fa.fai").write_bytes(
        f"x\t{len(seq)}\t{len(header)}\t4\t6\n".encode()
    )
    return p


def findings(file, reference=None):
    return {i: f.count for i, f in scan(file, reference).findings.items() if f.count}


@pytest.mark.parametrize(
    ("pos", "ref", "alt", "expected"),
    [
        (1, "GA", "A", {}),
        (1, "T", "TTAACT", {}),
        (3, "TTTAT", "TTTGT,T", {"VG007": 1}),
        (2, "CAGT", "T", {"VG007": 1}),
        (3, "AA", "A", {"VG007": 1}),
        (3, "TAT", "TGT", {"VG018": 1}),
        (3, "CT", "CAT", {"VG018": 1}),
        (3, "AAAC", "AAACAAAC", {"VG007": 1, "VG018": 1}),
        (3, "A", "G,<NON_REF>", {}),
        (3, "AT", "A,<NON_REF>", {}),
        (3, "AT", "AT", {}),
        (3, "C", "<del>", {}),
        (3, "c", "T", {"VG019": 1}),
    ],
)
def test_alleles(pos, ref, alt, expected, tmp_path):
    assert findings(vcf(tmp_path, [(pos, ref, alt, "0/1")])) == expected


@pytest.mark.parametrize(
    ("records", "expected"),
    [
        ([("C", "<INS>", "0/1")] * 2, {}),
        ([("C", ".", "./."), ("C", "A]chrY:3]", "0/1")], {}),
        ([("C", "G", "0/1"), ("C", "T", "1/1")], {"VG016": 1}),
        ([("C", "G", "./."), ("C", "T", "1/1")], {"VG016": 1}),
        ([("C", "G", "0/."), ("C", "T", "1/1")], {"VG017": 1}),
        ([("C", "G", "0/1"), ("C", "T", ".|1")], {"VG017": 1}),
        ([("C", "G", "0/1"), ("A", "T", "0/1")], {}),
        ([("C", "G", "0/1")] * 3, {"VG013": 2}),
    ],
)
def test_one_site(records, expected, tmp_path):
    assert findings(vcf(tmp_path, [(7, *r) for r in records])) == expected


@pytest.mark.parametrize(
    ("ref", "alt", "expected"),
    [
        ("T", "C", "VG005"),
        ("G", "C", "VG005"),
        ("G", "A", "VG014"),
        ("A", "G", "VG006"),
        ("AT", "A", "VG006"),
    ],
)
def test_reference_comparison(ref, alt, expected, tmp_path):
    assert findings(vcf(tmp_path, [(6, ref, alt, "0/1")]), fasta(tmp_path)) == {
        expected: 1
    }


@pytest.mark.parametrize("size", [2, 3, 4])
def test_offset_threshold(size, tmp_path):
    rows = [
        (1, "C", "T", "0/1"),
        (3, "T", "C", "0/1"),
        (5, "C", "T", "0/1"),
        (7, "T", "C", "0/1"),
    ][:size]
    found = findings(vcf(tmp_path, rows), fasta(tmp_path))
    assert found == ({"VG006": 2} if size == 2 else {"VG015": 1})


def test_compression_and_line_endings(tmp_path):
    p = vcf(tmp_path, [(3, "AA", "A", "0/1")])
    data = p.read_bytes()
    expected = findings(p)
    packed = tmp_path / "surprise.vcf"
    # Concatenated gzip members use the same reader path as bgzip blocks.
    packed.write_bytes(gzip.compress(data[:23]) + gzip.compress(data[23:]))
    assert findings(packed) == expected
    p.write_bytes(data.replace(b"\n", b"\r\n"))
    assert findings(p) == {**expected, "VG008": data.count(b"\n")}


@pytest.mark.parametrize(
    ("raw", "ref", "hint"),
    [
        (b"BCF\x02\x02", False, "BCF"),
        (gzip.compress(b"BCF\x02\x01"), False, "BCF"),
        (b"##fileformat=VCFv4.2\n", False, "#CHROM"),
        (b"#CHROM\n", True, "samtools faidx"),
        (b"\x1f\x8b\x00", False, ""),
        (None, False, ""),
    ],
)
def test_uncheckable_files_have_no_report(raw, ref, hint, tmp_path, capsys):
    path = tmp_path / "input"
    if raw is not None:
        path.write_bytes(raw)
    args = ["check", str(path), "--json", str(tmp_path / "out")]
    if ref:
        f = tmp_path / "ref"
        f.write_bytes(b">x\nC\n")
        args += ["--reference", str(f)]
    assert main(args) == 2
    output = capsys.readouterr()
    assert output.out == "" and len(output.err.strip().splitlines()) == 1
    assert hint in output.err and not (tmp_path / "out").exists()


def test_unreadable_lines_and_no_network(tmp_path, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("The checker tried to open a socket")

    monkeypatch.setattr(socket, "socket", forbidden)
    path = vcf(tmp_path, [(3, "A", "G", "0/1")])
    with path.open("ab") as stream:
        stream.write(b"\nnot a record\n")
    rc, data, text = check_with_json(tmp_path, capsys, path, None)
    assert (rc, data["unreadable_lines"], data["records"]) == (0, 1, 1)
    assert "Unreadable lines: 1\n" in text


def test_evidence_stops_at_five_while_count_keeps_rising(tmp_path):
    path = vcf(tmp_path, [(pos, "c", "G", "0/1") for pos in range(1, 9)])
    finding = scan(path).findings["VG019"]
    assert finding.count == 8
    assert finding.evidence == [f"Line {pos + 4}: x:{pos} c>G." for pos in range(1, 6)]


@pytest.mark.parametrize(("matches", "shifted"), [(8, False), (9, True)])
def test_nine_tenths_uses_all_comparable_records(tmp_path, matches, shifted):
    seq = "ACGTACGTACGT"
    rows = [(p, seq[p], "N", "1/1") for p in range(1, matches + 1)]
    rows.extend((p, "N", "C", "1/1") for p in range(matches + 1, 11))
    actual = findings(vcf(tmp_path, rows), fasta(tmp_path, seq))
    assert ("VG015" in actual) == shifted
    if shifted:
        assert actual == {"VG015": 1}
    else:
        assert sum(actual.values()) == 10


def test_partial_genotype_at_repeated_site_uses_its_format_field(tmp_path):
    path = vcf(tmp_path, [(2, "A", "G", "0/1"), (2, "A", "T", "1/1")])
    data = path.read_bytes().replace(b"\tGT\t0/1\n", b"\tDP:GT:XX\t4:0/.:yes\n")
    path.write_bytes(data)
    assert findings(path) == {"VG017": 1}
    path.write_bytes(data.replace(b"4:0/.:yes", b"0/.:1/1:0/."))
    assert findings(path) == {"VG016": 1}


def test_json_output_cannot_overwrite_the_vcf_or_reference(tmp_path, capsys):
    path = vcf(tmp_path, [(1, "A", "C", "0/1")])
    ref = fasta(tmp_path)
    for output in (path, ref, tmp_path / "genome.fa.fai"):
        original = output.read_bytes()
        assert (
            main(["check", str(path), "--reference", str(ref), "--json", str(output)])
            == 2
        )
        captured = capsys.readouterr()
        assert not captured.out and "separate from the input" in captured.err
        assert output.read_bytes() == original
