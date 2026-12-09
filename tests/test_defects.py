import json
import tomllib
from pathlib import Path

import pytest
from compare_vcf import Vcf, alt_haplotype, equivalent_indels, read_fasta

from vcf_gauntlet.cli import build_corpus

ROOT = Path(__file__).resolve().parents[1]
ALIASES = {"chr1": "1", "chr2": "2", "chr3": "3", "chrX": "X", "chrM": "MT"}
CONTIG_HEADER = "##contig=<ID="
SLUGS = {
    "VG001": "contig-names-unprefixed",
    "VG002": "contig-lines-missing",
    "VG003": "contig-order-mito-first",
    "VG004": "positions-unsorted",
    "VG005": "ref-alt-swapped",
    "VG006": "ref-mismatch",
    "VG007": "indels-right-aligned",
    "VG008": "crlf-line-endings",
}


@pytest.fixture(scope="module", params=["canonical", "alternate"])
def corpus(request, tmp_path_factory):
    if request.param == "canonical":
        return ROOT / "corpus"
    directory = tmp_path_factory.mktemp("defect-corpus")
    build_corpus(directory, seed="alternate defect test seed")
    return directory


@pytest.fixture
def base(corpus):
    return Vcf.from_bytes((corpus / "base.vcf").read_bytes())


def defect_bytes(corpus: Path, defect_id: str) -> bytes:
    return (corpus / "defects" / f"{defect_id}-{SLUGS[defect_id]}.vcf").read_bytes()


def test_catalogue_injectors_files_and_manifest_are_one_to_one(corpus):
    from vcf_gauntlet.defects import INJECTORS

    paths = {}
    for entry in (ROOT / "catalogue" / "defects").glob("*.toml"):
        data = tomllib.loads(entry.read_bytes().decode("utf-8"))
        defect_id = data["id"]
        assert data["slug"] == SLUGS[defect_id]
        assert entry.stem == f"{defect_id}-{data['slug']}"
        assert defect_id not in paths
        paths[defect_id] = f"defects/{entry.stem}.vcf"
    assert SLUGS.keys() == paths.keys() == INJECTORS.keys()
    assert all(callable(fn) for fn in INJECTORS.values())
    assert len(set(INJECTORS.values())) == len(SLUGS)
    generated = {
        p.relative_to(corpus).as_posix()
        for p in (corpus / "defects").rglob("*")
        if p.is_file()
    }
    assert generated == set(paths.values())
    manifest = json.loads((corpus / "manifest.json").read_bytes())
    observed = [
        (item["defect_id"], item["path"])
        for item in manifest["files"]
        if item["defect_id"] is not None
    ]
    assert sorted(observed) == sorted(paths.items())
    base_paths = sorted(
        item["path"] for item in manifest["files"] if item["defect_id"] is None
    )
    assert base_paths == [
        "base.vcf",
        "reference.dict",
        "reference.fa",
        "reference.fa.fai",
        "samples.psam",
    ]


def test_vg001_only_contig_names_change(corpus, base):
    renamed = Vcf.from_bytes(defect_bytes(corpus, "VG001"))
    inverse = {alias: name for name, alias in ALIASES.items()}
    for i, line in enumerate(renamed.header):
        if line.startswith(CONTIG_HEADER):
            alias, suffix = line.removeprefix(CONTIG_HEADER).split(",", 1)
            renamed.header[i] = f"{CONTIG_HEADER}{inverse[alias]},{suffix}"
    for row in renamed.rows:
        row[0] = inverse[row[0]]
    assert renamed == base


def test_vg002_only_contig_headers_are_absent(corpus, base):
    missing = Vcf.from_bytes(defect_bytes(corpus, "VG002"))
    assert missing.header == [
        line for line in base.header if not line.startswith(CONTIG_HEADER)
    ]
    assert missing.rows == base.rows
    fasta = read_fasta(corpus / "reference.fa")
    first_contig = missing.header.index("##reference=reference.fa") + 1
    missing.header[first_contig:first_contig] = [
        f"{CONTIG_HEADER}{name},length={len(seq)}>" for name, seq in fasta.items()
    ]
    assert missing == base


def test_vg003_only_complete_contig_blocks_move(corpus, base):
    reordered = Vcf.from_bytes(defect_bytes(corpus, "VG003"))
    by_contig = {
        line.removeprefix(CONTIG_HEADER).split(",", 1)[0]: line
        for line in base.header
        if line.startswith(CONTIG_HEADER)
    }
    order = ["chrM", "chr1", "chr2", "chr3", "chrX"]
    expected_header = iter(by_contig[name] for name in order)
    assert reordered.header == [
        next(expected_header) if line.startswith(CONTIG_HEADER) else line
        for line in base.header
    ]
    assert reordered.rows == [
        row for name in order for row in base.rows if row[0] == name
    ]
    reference_order = list(read_fasta(corpus / "reference.fa"))
    reordered.rows.sort(key=lambda row: reference_order.index(row[0]))
    first = next(
        i for i, line in enumerate(reordered.header) if line.startswith(CONTIG_HEADER)
    )
    mito_line = reordered.header.pop(first)
    reordered.header.insert(first + reference_order.index("chrM"), mito_line)
    reordered.assert_repaired(base)


def test_vg004_only_first_two_chr2_records_are_swapped(corpus, base):
    swapped = Vcf.from_bytes(defect_bytes(corpus, "VG004"))
    first, second = [i for i, row in enumerate(base.rows) if row[0] == "chr2"][:2]
    base.assert_unchanged_except(swapped, {first, second})
    swapped.rows[first], swapped.rows[second] = (
        swapped.rows[second],
        swapped.rows[first],
    )
    assert swapped == base


def test_vg005_swapped_alleles_preserve_sample_genotypes(corpus, base):
    swapped = Vcf.from_bytes(defect_bytes(corpus, "VG005"))
    index = base.first_snv("chr3")
    base.assert_unchanged_except(swapped, {index})
    original, changed = base.rows[index], swapped.rows[index]
    assert changed[:3] == original[:3] and changed[5:9] == original[5:9]
    assert changed[3:5] == [original[4], original[3]]
    for before, after in zip(original[9:], changed[9:], strict=True):
        # Decode the alleles to nucleotides. Unphased pairs are unordered.
        old_pair = sorted(original[3 + int(a)] for a in before.split("/"))
        new_pair = sorted(changed[3 + int(a)] for a in after.split("/"))
        assert old_pair == new_pair
        assert after in {"0/0", "0/1", "1/1"}
    if corpus == ROOT / "corpus":
        assert changed[:2] == ["chr3", "117"]
        assert changed[3:5] == ["C", "G"] and changed[9:] == ["1/1", "0/1", "0/0"]
    true_ref = read_fasta(corpus / "reference.fa")["chr3"][int(changed[1]) - 1]
    assert changed[4] == true_ref != changed[3]
    changed[3], changed[4] = changed[4], changed[3]
    changed[9:] = [gt.translate(str.maketrans("01", "10")) for gt in changed[9:]]
    swapped.assert_repaired(base)


def test_vg006_only_one_ref_is_replaced(corpus, base):
    invalid = Vcf.from_bytes(defect_bytes(corpus, "VG006"))
    index = base.first_snv("chrX")
    base.assert_unchanged_except(invalid, {index})
    row = invalid.rows[index]
    actual = read_fasta(corpus / "reference.fa")[row[0]][int(row[1]) - 1]
    assert row[3] == min(set("ACGT") - {actual, row[4]})
    if corpus == ROOT / "corpus":
        assert row[:2] == ["chrX", "134"] and row[3:5] == ["A", "T"]
    row[3] = actual
    assert invalid == base


def test_vg007_only_three_equivalent_indels_move_to_rightmost_positions(corpus, base):
    shifted = Vcf.from_bytes(defect_bytes(corpus, "VG007"))
    expected = {
        1000: (1011, "AA", "A"),
        2500: (2516, "A", "ACA"),
        4000: (4012, "CGTC", "C"),
    }
    indices = {
        i
        for i, row in enumerate(base.rows)
        if row[0] == "chr1" and int(row[1]) in expected
    }
    assert len(indices) == 3
    base.assert_unchanged_except(shifted, indices)
    sequence = read_fasta(corpus / "reference.fa")["chr1"]
    for i in indices:
        original, changed = base.rows[i], shifted.rows[i]
        haplotype = alt_haplotype(sequence, original)
        assert alt_haplotype(sequence, changed) == haplotype
        placements = list(
            equivalent_indels(sequence, haplotype, len(original[3]), len(original[4]))
        )
        rightmost, ref, alt = placements[-1]
        assert (rightmost, ref, alt) == expected[int(original[1])]
        assert (changed[1], changed[3], changed[4]) == (str(rightmost), ref, alt)
        leftmost, changed[3], changed[4] = placements[0]
        changed[1] = str(leftmost)
    assert shifted == base


def test_vg008_only_line_endings_change(corpus):
    lf = (corpus / "base.vcf").read_bytes()
    crlf = defect_bytes(corpus, "VG008")
    assert b"\r" not in lf and lf.endswith(b"\n")
    assert crlf == lf.replace(b"\n", b"\r\n")
    assert crlf.replace(b"\r\n", b"\n") == lf
