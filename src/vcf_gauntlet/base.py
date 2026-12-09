"""Build the synthetic answer-key VCF. Positions throughout are one-based."""

from dataclasses import dataclass

from .prng import pick, randint
from .reference import REPEATS

_DNA = "ACGT"
_SAMPLES = (("S1", 2), ("S2", 2), ("S3", 2))
_SNV_COUNTS = {"chr1": 16, "chr2": 14, "chr3": 10, "chrX": 8, "chrM": 3}
_BIALLELIC_GENOTYPES = (
    ("0/0", "0/1", "1/1"),
    ("0/1", "0/0", "0/1"),
    ("1/1", "0/1", "0/0"),
)


@dataclass(frozen=True)
class _Record:
    contig: str
    pos: int
    ref: str
    alts: tuple[str, ...]
    dp: int
    genotypes: tuple[str, ...]

    def row(self) -> str:
        return "\t".join(
            (
                self.contig,
                str(self.pos),
                ".",
                self.ref,
                ",".join(self.alts),
                ".",
                "PASS",
                f"DP={self.dp}",
                "GT",
                *self.genotypes,
            )
        )


def is_left_aligned_and_parsimonious(
    sequence: str, pos: int, ref: str, alt: str
) -> bool:
    """Check a pure insertion/deletion against its contig, including its anchor.

    Exactly one allele must be a single anchor. If both alleles end in the
    same base we can strip that suffix and prepend the preceding reference
    base, yielding an equivalent edit one position earlier.
    """
    if not (ref and alt) or len(ref) == len(alt) or min(len(ref), len(alt)) != 1:
        return False
    if pos < 1 or sequence[pos - 1 : pos - 1 + len(ref)] != ref:
        return False
    if any(base not in _DNA for base in ref + alt):
        return False
    if pos == 1:
        return ref[0] == alt[0] or ref[-1] == alt[-1]
    return ref[0] == alt[0] and ref[-1] != alt[-1]


def _record(
    seed: str,
    label: str,
    contig: str,
    pos: int,
    ref: str,
    alts: tuple[str, ...],
    genotypes: tuple[str, ...] | None = None,
) -> _Record:
    if genotypes is None:
        genotypes = pick(seed, label + "/gt", 0, _BIALLELIC_GENOTYPES)
    return _Record(
        contig,
        pos,
        ref,
        alts,
        randint(seed, label + "/dp", 0, 12, 90),
        genotypes,
    )


def _snv(
    seed: str,
    sequence: str,
    contig: str,
    center: int,
    allele_count: int,
    genotypes: tuple[str, ...] | None = None,
) -> _Record:
    site_class = "snv" if allele_count == 1 else "multiallelic-snv"
    label = f"base/{contig}/{site_class}/{center}"
    pos = randint(seed, label + "/pos", 0, center - 15, center + 15)
    ref = sequence[pos - 1]
    choices = [base for base in _DNA if base != ref]
    alts = []
    for index in range(allele_count):
        alt = pick(seed, label + "/alt", index, choices)
        alts.append(alt)
        choices.remove(alt)
    return _record(seed, label, contig, pos, ref, tuple(alts), genotypes)


def _indel(seed: str, sequence: str, contig: str, center: int, size: int) -> _Record:
    """Positive size inserts bases, negative size deletes bases."""
    kind = "insertion" if size > 0 else "deletion"
    label = f"base/{contig}/{kind}/{center}"
    positions = range(center - 15, center + 16)
    if size > 0:
        pos = pick(seed, label + "/pos", 0, positions)
        anchor = sequence[pos - 1]
        payload = "".join(pick(seed, label + "/alt", i, _DNA) for i in range(size - 1))
        payload += pick(seed, label + "/alt", size - 1, _DNA.replace(anchor, ""))
        ref, alt = anchor, anchor + payload
    else:
        # A canonical deletion has different anchor and final deleted bases.
        deleted_bases = -size
        candidates = [
            p for p in positions if sequence[p - 1] != sequence[p - 1 + deleted_bases]
        ]
        if not candidates:
            raise ValueError(
                f"No left-aligned {kind} of {deleted_bases} bases near {contig}:{center}"
            )
        pos = pick(seed, label + "/pos", 0, candidates)
        ref = sequence[pos - 1 : pos + deleted_bases]
        alt = ref[0]
    return _record(seed, label, contig, pos, ref, (alt,))


def _repeat_sites(reference: dict[str, str]) -> dict[tuple[str, int], tuple[str, str]]:
    sites = {}
    for repeat in REPEATS:
        pos = repeat.start - 1
        anchor = reference[repeat.contig][pos - 1]
        long_allele = anchor + repeat.motif
        sites[repeat.contig, pos] = (
            (anchor, long_allele) if repeat.motif == "CA" else (long_allele, anchor)
        )
    return sites


def _validate(reference: dict[str, str], records: list[_Record]) -> None:
    if len(records) >= 200:
        raise ValueError("Clean VCF must contain fewer than 200 records")
    if {site.contig for site in records} != set(reference):
        raise ValueError("Clean VCF must include records on every reference contig")
    order = {contig: i for i, contig in enumerate(reference)}
    previous_rank = -1
    previous_end = 0
    repeat_sites = _repeat_sites(reference)
    seen_repeats = set()
    counts = {"snv": 0, "multiallelic": 0, "insertion": 0, "deletion": 0}
    for site in records:
        contig, pos, ref, alts = site.contig, site.pos, site.ref, site.alts
        where = f"{contig}:{pos}"
        seq = reference[contig]
        end = pos + len(ref) - 1
        rank = order[contig]
        if rank < previous_rank or (rank == previous_rank and pos - previous_end <= 10):
            raise ValueError(
                f"Ordering or ten-base inter-record gap violated at {where}"
            )
        previous_rank, previous_end = rank, end
        if pos <= 10 or end > len(seq) - 10:
            raise ValueError(f"Record too close to a contig end at {where}")
        if not ref or seq[pos - 1 : end] != ref:
            raise ValueError(f"REF mismatch at {where}")
        if not alts or ref in alts or len(alts) != len(set(alts)):
            raise ValueError(f"Missing, redundant or duplicate ALT at {where}")
        if any(not alt or any(base not in _DNA for base in alt) for alt in alts):
            raise ValueError(f"Non-DNA ALT at {where}")
        if len(site.genotypes) != len(_SAMPLES) or site.dp < 0:
            raise ValueError(f"Invalid sample count or DP at {where}")
        allowed = {str(i) for i in range(len(alts) + 1)}
        carried = set()
        for (name, sex), genotype in zip(_SAMPLES, site.genotypes, strict=True):
            alleles = genotype.split("/")
            if (
                contig == "chrX"
                and sex == 2
                and genotype.count("/") + genotype.count("|") != 1
            ):
                raise ValueError(
                    f"Female sample {name} requires a diploid chrX genotype at {where}"
                )
            if len(alleles) != 2 or not set(alleles) <= allowed:
                raise ValueError(f"Invalid diploid unphased genotype at {where}")
            carried.update(alleles)
        if allowed - {"0"} - carried:
            raise ValueError(f"ALT absent from all samples at {where}")

        key = (contig, pos)
        if key in repeat_sites:
            if (ref, *alts) != repeat_sites[key]:
                raise ValueError(f"Incorrect repeat indel at {where}")
            seen_repeats.add(key)
        elif any(
            r.contig == contig and pos <= r.end + 20 and end >= r.start - 20
            for r in REPEATS
        ):
            raise ValueError(f"Record within twenty bases of a repeat at {where}")

        if len(ref) == 1 and all(len(alt) == 1 for alt in alts) and len(alts) <= 2:
            counts["snv" if len(alts) == 1 else "multiallelic"] += 1
        elif len(alts) == 1 and is_left_aligned_and_parsimonious(
            seq, pos, ref, alts[0]
        ):
            counts["insertion" if len(ref) < len(alts[0]) else "deletion"] += 1
        else:
            raise ValueError(f"Unsupported record or unnormalized indel at {where}")
    if seen_repeats != repeat_sites.keys():
        raise ValueError("Clean VCF must contain one indel at every planted repeat")
    if counts != dict(
        snv=sum(_SNV_COUNTS.values()), multiallelic=2, insertion=3, deletion=4
    ):
        raise ValueError(f"Unexpected clean VCF record counts: {counts}")
    multi_rows = {r.genotypes for r in records if len(r.alts) == 2}
    if len(multi_rows) != 2 or not any("1/2" in row for row in multi_rows):
        raise ValueError("Multiallelic genotype rows must be distinct and include 1/2")


def build_base(seed: str, reference: dict[str, str]) -> str:
    """Return a validated clean VCF with a trailing LF."""
    records = []
    # Each center reserves its own 31-base window. A new site in a free window
    # needs no shared counter and cannot displace an existing site.
    for contig, count in _SNV_COUNTS.items():
        for index in range(count):
            records.append(_snv(seed, reference[contig], contig, 121 + 360 * index, 1))
    for contig, center, genotypes in (
        ("chr1", 301, ("0/1", "1/2", "0/0")),
        ("chr2", 2101, ("0/0", "2/2", "0/1")),
    ):
        records.append(_snv(seed, reference[contig], contig, center, 2, genotypes))
    for contig, center, size in (
        ("chr2", 1020, 1),
        ("chr3", 1020, 2),
        ("chrX", 1740, -1),
        ("chrM", 650, -2),
    ):
        records.append(_indel(seed, reference[contig], contig, center, size))
    for (contig, pos), (ref, alt) in _repeat_sites(reference).items():
        label = f"base/{contig}/repeat-indel/{pos}"
        records.append(_record(seed, label, contig, pos, ref, (alt,)))
    order = {contig: i for i, contig in enumerate(reference)}
    records.sort(key=lambda r: (order[r.contig], r.pos))
    _validate(reference, records)

    lines = [
        "##fileformat=VCFv4.2",
        "##reference=reference.fa",
        *(f"##contig=<ID={name},length={len(seq)}>" for name, seq in reference.items()),
        '##INFO=<ID=DP,Number=1,Type=Integer,Description="Total read depth">',
        '##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">',
        "#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\t"
        + "\t".join(name for name, _ in _SAMPLES),
        *(record.row() for record in records),
    ]
    return "\n".join(lines) + "\n"


def build_psam() -> str:
    """Return sample IDs and sex codes in VCF sample order."""
    return "#IID\tSEX\n" + "".join(f"{name}\t{sex}\n" for name, sex in _SAMPLES)
