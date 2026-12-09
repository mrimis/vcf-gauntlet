"""Create the synthetic reference, FASTA index and sequence dictionary."""

from dataclasses import dataclass
from hashlib import md5
from pathlib import Path

from .prng import pick

CONTIGS = (
    ("chr1", 6000),
    ("chr2", 5000),
    ("chr3", 4000),
    ("chrX", 3000),
    ("chrM", 1000),
)
BASES = "ACGT"
LINE_BASES = 60


@dataclass(frozen=True)
class Repeat:
    """A tandem repeat with 1-based, inclusive genomic coordinates."""

    contig: str
    start: int
    motif: str
    units: int

    @property
    def end(self) -> int:
        return self.start + len(self.motif) * self.units - 1


REPEATS = (
    Repeat("chr1", 1001, "A", 12),
    Repeat("chr1", 2501, "CA", 8),
    Repeat("chr1", 4001, "GTC", 5),
)


def validate_reference(reference: dict[str, str]) -> None:
    """Catch reference or coordinate errors before any files are written."""
    if tuple(reference) != tuple(name for name, _ in CONTIGS):
        raise ValueError("reference contigs must have the canonical names and order")
    for name, length in CONTIGS:
        sequence = reference[name]
        if len(sequence) != length or set(sequence).difference(BASES):
            raise ValueError(f"{name} must contain exactly {length} A/C/G/T bases")
    if sum(map(len, reference.values())) >= 20_000:
        raise ValueError("reference length must be under 20,000 bases")
    for i, repeat in enumerate(REPEATS):
        sequence = reference[repeat.contig]
        if not 1 < repeat.start <= repeat.end < len(sequence):
            raise ValueError(f"{repeat} must have flanking bases on both sides")
        if sequence[repeat.start - 1 : repeat.end] != repeat.motif * repeat.units:
            raise ValueError(
                f"incorrect repeat sequence at {repeat.contig}:{repeat.start}"
            )
        if (
            sequence[repeat.start - 2] == repeat.motif[-1]
            or sequence[repeat.end] == repeat.motif[0]
        ):
            raise ValueError(
                f"flanking base extends repeat at {repeat.contig}:{repeat.start}"
            )
        for earlier in REPEATS[:i]:
            if earlier.contig == repeat.contig and repeat.start - earlier.end - 1 < 500:
                raise ValueError(
                    "planted repeats must be ordered and separated by at least 500 bp"
                )


def build_reference(seed: str) -> dict[str, str]:
    """Generate bases by contig and zero-based offset, then plant the repeats."""
    reference = {}
    for name, length in CONTIGS:
        label = f"reference/{name}/bases"
        bases = [pick(seed, label, i, BASES) for i in range(length)]
        for repeat in REPEATS:
            if repeat.contig != name:
                continue
            bases[repeat.start - 1 : repeat.end] = repeat.motif * repeat.units
            flank_choices = [
                base
                for base in BASES
                if base not in (repeat.motif[0], repeat.motif[-1])
            ]
            flank_label = f"reference/{name}/repeat/{repeat.start}/flank"
            bases[repeat.start - 2] = pick(seed, flank_label, 0, flank_choices)
            bases[repeat.end] = pick(seed, flank_label, 1, flank_choices)
        reference[name] = "".join(bases)
    validate_reference(reference)
    return reference


def write_reference(directory: Path, reference: dict[str, str]) -> None:
    """Write the FASTA, its byte index and its SAM sequence dictionary with LF."""
    validate_reference(reference)
    directory.mkdir(parents=True, exist_ok=True)
    fasta = bytearray()
    index = []
    dictionary = ["@HD\tVN:1.6\n"]
    for name, sequence in reference.items():
        checksum = md5(sequence.encode("ascii"), usedforsecurity=False).hexdigest()
        dictionary.append(f"@SQ\tSN:{name}\tLN:{len(sequence)}\tM5:{checksum}\n")
        fasta.extend(f">{name}\n".encode("ascii"))
        offset = len(fasta)
        index.append(
            f"{name}\t{len(sequence)}\t{offset}\t{LINE_BASES}\t{LINE_BASES + 1}\n"
        )
        for start in range(0, len(sequence), LINE_BASES):
            fasta.extend(sequence[start : start + LINE_BASES].encode("ascii"))
            fasta.extend(b"\n")
    (directory / "reference.fa").write_bytes(fasta)
    (directory / "reference.fa.fai").write_bytes("".join(index).encode("ascii"))
    (directory / "reference.dict").write_bytes("".join(dictionary).encode("ascii"))
