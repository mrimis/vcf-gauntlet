import hashlib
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
    "VG009": "chrom-unprefixed-in-records",
    "VG010": "contig-lengths-mismatch",
    "VG011": "info-undeclared",
    "VG012": "contig-blocks-interleaved",
    "VG013": "duplicate-record",
    "VG014": "ref-alt-strand-flipped",
    "VG015": "positions-zero-based",
    "VG016": "multiallelic-split-ref",
    "VG017": "multiallelic-split-missing",
    "VG018": "indel-padded",
    "VG019": "alleles-lowercase",
    "VG020": "no-final-newline",
    "VG021": "genotypes-as-dates",
    "VG022": "genotype-allele-not-listed",
    "VG023": "info-value-count",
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


def test_vg009_record_chrom_names_only(corpus, base):
    renamed = Vcf.from_bytes(defect_bytes(corpus, "VG009"))
    assert renamed.header == base.header
    for before, after in zip(base.rows, renamed.rows, strict=True):
        assert after == [ALIASES[before[0]], *before[1:]]


def test_vg010_only_declared_lengths_exceed_reference_by_1000(corpus, base):
    mismatch = Vcf.from_bytes(defect_bytes(corpus, "VG010"))
    for name, seq in read_fasta(corpus / "reference.fa").items():
        correct = f"##contig=<ID={name},length={len(seq)}>"
        index = base.header.index(correct)
        assert (
            mismatch.header[index] == f"##contig=<ID={name},length={len(seq) + 1000}>"
        )
        mismatch.header[index] = correct
    assert mismatch == base


def test_vg011_only_dp_declaration_is_missing(corpus, base):
    missing = Vcf.from_bytes(defect_bytes(corpus, "VG011"))
    (declaration,) = (line for line in base.header if line.startswith("##INFO=<ID=DP,"))
    assert missing.header == [line for line in base.header if line != declaration]
    assert missing.rows == base.rows
    assert all(row[7].startswith("DP=") for row in missing.rows)


def test_vg012_only_last_chr1_record_moves_after_first_chr2_record(corpus, base):
    interleaved = Vcf.from_bytes(defect_bytes(corpus, "VG012"))
    last_chr1 = next(row for row in reversed(base.rows) if row[0] == "chr1")
    first_chr2 = next(row for row in base.rows if row[0] == "chr2")
    if corpus == ROOT / "corpus":
        assert last_chr1[1] == "5508" and first_chr2[1] == "122"
    position = interleaved.rows.index(first_chr2) + 1
    assert interleaved.rows.pop(position) == last_chr1
    interleaved.rows.insert(base.rows.index(last_chr1), last_chr1)
    assert interleaved == base


def test_vg013_removing_second_copy_restores_original_bytes(corpus):
    source = (corpus / "base.vcf").read_bytes()
    repeated = defect_bytes(corpus, "VG013").splitlines(keepends=True)
    assert sum(not row.startswith(b"#") for row in repeated) == 61
    first = next(i for i, row in enumerate(repeated) if row.startswith(b"chr3\t"))
    assert repeated.pop(first + 1) == repeated[first]
    assert b"".join(repeated) == source


def test_vg014_only_first_noncomplementary_chr2_snv_flips_strands(corpus, base):
    flipped = Vcf.from_bytes(defect_bytes(corpus, "VG014"))
    complementary = ({"A", "T"}, {"C", "G"})
    index = next(
        i
        for i, row in enumerate(base.rows)
        if row[0] == "chr2"
        and len(row[3]) == len(row[4]) == 1
        and set(row[3:5]) not in complementary
    )
    base.assert_unchanged_except(flipped, {index})
    before, after = base.rows[index], flipped.rows[index]
    assert before[:3] == after[:3] and before[5:] == after[5:]
    assert {before[3], after[3]} in complementary
    assert {before[4], after[4]} in complementary
    true_ref = read_fasta(corpus / "reference.fa")["chr2"][int(after[1]) - 1]
    assert true_ref == before[3] != after[3]
    if corpus == ROOT / "corpus":
        assert (after[1], *after[3:5]) == ("122", "G", "A")


def test_vg015_only_chr3_positions_decrease_by_one(corpus, base):
    shifted = Vcf.from_bytes(defect_bytes(corpus, "VG015"))
    indices = [i for i, row in enumerate(base.rows) if row[0] == "chr3"]
    assert len(indices) == 11
    base.assert_unchanged_except(shifted, set(indices))
    for index in indices:
        before, after = base.rows[index], shifted.rows[index]
        assert after == [before[0], str(int(before[1]) - 1), *before[2:]]
    if corpus == ROOT / "corpus":
        assert [int(shifted.rows[i][1]) for i in indices] == [
            116,
            491,
            842,
            1026,
            1198,
            1547,
            1908,
            2288,
            2641,
            2999,
            3356,
        ]


@pytest.mark.parametrize(
    ("defect_id", "other_alt", "canonical_gts"),
    [
        ("VG016", "0", ["0/1 1/0 0/0", "0/0 0/1 0/0", "0/0 0/0 0/1", "0/0 1/1 0/0"]),
        ("VG017", ".", ["0/1 1/. 0/0", "0/. ./1 0/0", "0/0 ./. 0/1", "0/0 1/1 0/."]),
    ],
)
def test_vg016_vg017_only_multiallelic_sites_split_in_alt_order(
    corpus, base, defect_id, other_alt, canonical_gts
):
    split = Vcf.from_bytes(defect_bytes(corpus, defect_id))
    assert split.header == base.header and len(split.rows) == 62
    output_rows = iter(split.rows)
    split_records = []
    # Read each allele slot down the two output rows and recover its original index.
    allele_codes = {("0", "0"): "0", ("1", other_alt): "1", (other_alt, "1"): "2"}
    for before in base.rows:
        first = next(output_rows)
        if "," not in before[4]:
            assert first == before
            continue
        second = next(output_rows)
        assert [first[4], second[4]] == before[4].split(",")
        for row in (first, second):
            assert row[:4] == before[:4] and row[5:9] == before[5:9]
        for gt, gt1, gt2 in zip(before[9:], first[9:], second[9:], strict=True):
            slots = zip(gt1.split("/"), gt2.split("/"), strict=True)
            assert [allele_codes[slot] for slot in slots] == gt.split("/")
        split_records.extend((first, second))
    assert next(output_rows, None) is None and len(split_records) == 4
    if corpus == ROOT / "corpus":
        assert [(r[0], r[1], r[3], r[4]) for r in split_records] == [
            ("chr1", "292", "A", "G"),
            ("chr1", "292", "A", "T"),
            ("chr2", "2103", "C", "G"),
            ("chr2", "2103", "C", "T"),
        ]
        assert [" ".join(r[9:]) for r in split_records] == canonical_gts


def test_vg018_only_first_chr2_insertion_gains_one_shared_trailing_base(corpus, base):
    padded = Vcf.from_bytes(defect_bytes(corpus, "VG018"))
    index = next(
        i
        for i, r in enumerate(base.rows)
        if r[0] == "chr2" and "," not in r[4] and len(r[3]) < len(r[4])
    )
    base.assert_unchanged_except(padded, {index})
    before, after = base.rows[index], padded.rows[index]
    sequence = read_fasta(corpus / "reference.fa")["chr2"]
    following_base = sequence[int(before[1])]
    assert after == [
        *before[:3],
        before[3] + following_base,
        before[4] + following_base,
        *before[5:],
    ]
    if corpus == ROOT / "corpus":
        assert (after[1], *after[3:5]) == ("1024", "CT", "CAT")


def test_vg019_only_first_chr1_snv_alleles_are_lowercase(corpus, base):
    lower = Vcf.from_bytes(defect_bytes(corpus, "VG019"))
    index = base.first_snv("chr1")
    base.assert_unchanged_except(lower, {index})
    before, after = base.rows[index], lower.rows[index]
    assert after == [*before[:3], before[3].lower(), before[4].lower(), *before[5:]]
    if corpus == ROOT / "corpus":
        assert (after[1], *after[3:5]) == ("127", "a", "c")


def test_vg020_missing_final_lf_is_only_byte_difference(corpus):
    truncated = defect_bytes(corpus, "VG020")
    assert not truncated.endswith(b"\n")
    assert truncated + b"\n" == (corpus / "base.vcf").read_bytes()


def test_vg021_only_month_day_genotypes_change(corpus, base):
    dates = Vcf.from_bytes(defect_bytes(corpus, "VG021"))
    assert dates.header == base.header
    replacements = {"1/1": "1-Jan", "1/2": "2-Jan", "2/2": "2-Feb"}
    changes = []
    for before, after in zip(base.rows, dates.rows, strict=True):
        assert after[:9] == before[:9]
        assert after[9:] == [replacements.get(gt, gt) for gt in before[9:]]
        row_changes = [
            (before[0], before[1], sample, gt, date)
            for sample, (gt, date) in enumerate(
                zip(before[9:], after[9:], strict=True), 1
            )
            if gt != date
        ]
        assert len(row_changes) <= 1
        changes.extend(row_changes)
    if corpus == ROOT / "corpus":
        assert len(changes) == 40
        assert sum(change[3:] == ("1/1", "1-Jan") for change in changes) == 38
        assert [change for change in changes if change[3] != "1/1"] == [
            ("chr1", "292", 2, "1/2", "2-Jan"),
            ("chr2", "2103", 2, "2/2", "2-Feb"),
        ]


def test_vg022_only_first_sample_of_first_chr2_snv_changes(corpus, base):
    invalid = Vcf.from_bytes(defect_bytes(corpus, "VG022"))
    index = base.first_snv("chr2")
    base.assert_unchanged_except(invalid, {index})
    before, after = base.rows[index], invalid.rows[index]
    assert after == [*before[:9], "0/2", *before[10:]]
    if corpus == ROOT / "corpus":
        assert before[9] == "0/1"
        assert after[:2] == ["chr2", "122"] and after[9:] == ["0/2", "0/0", "0/1"]


def test_vg023_only_dp_of_first_multiallelic_record_changes(corpus, base):
    repeated = Vcf.from_bytes(defect_bytes(corpus, "VG023"))
    index = next(i for i, row in enumerate(base.rows) if "," in row[4])
    base.assert_unchanged_except(repeated, {index})
    before, after = base.rows[index], repeated.rows[index]
    assert before[7].startswith("DP=") and before[7][3:].isdigit()
    assert after == [*before[:7], f"{before[7]},{before[7][3:]}", *before[8:]]
    if corpus == ROOT / "corpus":
        assert after[:2] == ["chr1", "292"] and after[7] == "DP=48,48"


@pytest.mark.parametrize(
    ("defect_id", "prefix"),
    [
        ("VG009", "102513441e5ad571"),
        ("VG010", "db5652b907786c0e"),
        ("VG011", "b39237d05ba02c11"),
        ("VG012", "743a1f931111cce6"),
        ("VG013", "dac6d3bb60c4680a"),
        ("VG014", "d9638b9a66696994"),
        ("VG015", "1ff062222cb74811"),
        ("VG016", "cf33f259e6522c0e"),
        ("VG017", "dec8333fe6d150cb"),
        ("VG018", "4f4e75d8b2277c95"),
        ("VG019", "b299c7cd2a853a6d"),
        ("VG020", "2512c31b1c0e1f7a"),
        ("VG021", "001bcbf8f404a2e7ec995b0588f29aefbf9eda66f9b35b3b43e0382ab763a43a"),
        ("VG022", "35cd33bd20fa4a75688ad29a5074bf0b8eb27a91eff0d80d92932b2f74fbc900"),
        ("VG023", "8e33f2188da258299ca9bc93e506d840d677fdf04bc58e061af2ce745b223f59"),
    ],
)
def test_canonical_bytes_match_reviewers_sha256_prefix(defect_id, prefix):
    data = defect_bytes(ROOT / "corpus", defect_id)
    assert hashlib.sha256(data).hexdigest().startswith(prefix)
