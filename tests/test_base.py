from collections import Counter
from dataclasses import replace

import pytest

from vcf_gauntlet import base as generator
from vcf_gauntlet.base import build_base, is_left_aligned_and_parsimonious
from vcf_gauntlet.reference import REPEATS, build_reference


@pytest.fixture(scope="module", params=("vcf-gauntlet", "another seed"))
def base(request):
    reference = build_reference(request.param)
    text = build_base(request.param, reference)
    assert text.endswith("\n") and "\r" not in text
    header = [line for line in text.splitlines() if line.startswith("#")]
    records = [
        line.split("\t") for line in text.splitlines() if not line.startswith("#")
    ]
    return reference, header, records


def test_header_and_fields(base):
    reference, header, records = base
    assert header[:2] == ["##fileformat=VCFv4.2", "##reference=reference.fa"]
    assert header[2:7] == [
        f"##contig=<ID={contig},length={len(sequence)}>"
        for contig, sequence in reference.items()
    ]
    assert header[7].startswith("##INFO=<ID=DP,Number=1,Type=Integer,")
    assert header[8].startswith("##FORMAT=<ID=GT,Number=1,Type=String,")
    columns = "#CHROM POS ID REF ALT QUAL FILTER INFO FORMAT S1 S2 S3".split()
    assert header[9:] == ["\t".join(columns)]
    assert len(records) == 60
    for fields in records:
        assert len(fields) == len(columns)
        assert fields[2] == "."
        assert fields[5:7] == [".", "PASS"]
        assert fields[7].startswith("DP=") and fields[7][3:].isdecimal()
        assert fields[8] == "GT"


def test_sort_reference_and_spacing(base):
    reference, _, records = base
    rank = {contig: i for i, contig in enumerate(reference)}
    positions = [(rank[fields[0]], int(fields[1])) for fields in records]
    assert positions == sorted(positions)
    assert {fields[0] for fields in records} == set(reference)
    previous_end = {}
    for fields in records:
        contig, pos, ref = fields[0], int(fields[1]), fields[3]
        sequence = reference[contig]
        end = pos + len(ref) - 1
        assert ref == sequence[pos - 1 : end]
        assert pos > 10 and end <= len(sequence) - 10
        if contig in previous_end:
            assert pos - previous_end[contig] - 1 >= 10
        previous_end[contig] = end
        for repeat in REPEATS:
            if repeat.contig != contig or pos == repeat.start - 1:
                continue
            assert end < repeat.start - 20 or pos > repeat.end + 20


def test_alleles_and_genotypes(base):
    reference, _, records = base
    counts = Counter()
    repeat_anchors = {(r.contig, r.start - 1) for r in REPEATS}
    for fields in records:
        contig, pos, ref, alts = (
            fields[0],
            int(fields[1]),
            fields[3],
            fields[4].split(","),
        )
        assert len(alts) == len(set(alts)) and ref not in alts
        assert all(alt and set(alt) <= set("ACGT") for alt in alts)
        observed = set()
        for gt in fields[9:]:
            alleles = gt.split("/")
            assert len(alleles) == 2 and all(allele.isdecimal() for allele in alleles)
            observed.update(map(int, alleles))
        assert set(range(1, len(alts) + 1)) <= observed <= set(range(len(alts) + 1))

        if len(ref) == 1 and all(len(alt) == 1 for alt in alts):
            counts[f"snv-{len(alts)}"] += 1
        else:
            (alt,) = alts
            assert ref[0] == alt[0] == reference[contig][pos - 1]
            assert is_left_aligned_and_parsimonious(reference[contig], pos, ref, alt)
            if (contig, pos) in repeat_anchors:
                counts["repeat"] += 1
            else:
                counts["ins" if len(alt) > len(ref) else "del"] += 1
    assert counts == {"snv-1": 51, "snv-2": 2, "repeat": 3, "ins": 2, "del": 2}


def test_multiallelic_samples_cover_distinct_genotypes(base):
    _, _, records = base
    rows = [fields[9:] for fields in records if "," in fields[4]]
    assert len(rows) == 2
    assert rows[0] != rows[1]
    assert any("1/2" in genotypes for genotypes in rows)


def test_female_sample_requires_diploid_x_genotype(monkeypatch):
    original = generator._record

    def haploid_x(*args, **kwargs):
        site = original(*args, **kwargs)
        if site.contig == "chrX":
            return replace(site, genotypes=("0", *site.genotypes[1:]))
        return site

    monkeypatch.setattr(generator, "_record", haploid_x)
    with pytest.raises(
        ValueError, match="Female sample S1 requires a diploid chrX genotype"
    ):
        build_base("ploidy", build_reference("ploidy"))


def test_helper_rejects_equivalent_right_shift_of_each_repeat_indel(base):
    reference, _, records = base
    sites = {(f[0], int(f[1])): (f[3], f[4]) for f in records}
    for repeat in REPEATS:
        seq = reference[repeat.contig]
        pos = repeat.start - 1
        ref, alt = sites[repeat.contig, pos]
        anchor = seq[pos - 1]
        unit = repeat.motif
        if unit == "CA":
            assert (ref, alt) == (anchor, anchor + unit)
        else:
            assert (ref, alt) == (anchor + unit, anchor)
        expected = seq[: pos - 1] + alt + seq[pos - 1 + len(ref) :]

        # Shift right one base. For an insertion, rotate the inserted unit
        # past the crossed base to preserve the alternate haplotype.
        shifted_ref = seq[pos : pos + len(ref)]
        shifted_alt = shifted_ref[0]
        if len(alt) > len(ref):
            shifted_alt += unit[1:] + unit[:1]
        assert seq[:pos] + shifted_alt + seq[pos + len(ref) :] == expected
        assert not is_left_aligned_and_parsimonious(
            seq, pos + 1, shifted_ref, shifted_alt
        )


@pytest.mark.parametrize(
    ("pos", "ref", "alt"),
    [(2, "A", "AT"), (2, "CG", "T"), (2, "CGT", "CT"), (2, "C", "C"), (0, "A", "AT")],
)
def test_helper_rejects_wrong_ref_anchor_or_redundant_padding(pos, ref, alt):
    assert not is_left_aligned_and_parsimonious("ACGTA", pos, ref, alt)
