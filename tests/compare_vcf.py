"""Independent comparisons for the plain-text corpus."""

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Vcf:
    header: list[str]
    rows: list[list[str]]

    @classmethod
    def from_bytes(cls, data: bytes) -> "Vcf":
        # Splitting exact delimiters keeps every byte significant. VG008 is
        # compared as raw bytes before its line endings are converted.
        assert data.endswith(b"\n") and b"\r" not in data
        lines = data[:-1].decode("ascii").split("\n")
        first = next(i for i, line in enumerate(lines) if not line.startswith("#"))
        return cls(lines[:first], [line.split("\t") for line in lines[first:]])

    def assert_unchanged_except(self, other: "Vcf", changed: set[int]) -> None:
        assert self.header == other.header
        assert len(self.rows) == len(other.rows)
        assert {i for i, row in enumerate(self.rows) if row != other.rows[i]} == changed

    def assert_repaired(self, answer: "Vcf") -> None:
        assert self.header == answer.header
        for repaired, expected in zip(self.rows, answer.rows, strict=True):
            assert repaired[:9] == expected[:9]
            for actual_gt, expected_gt in zip(repaired[9:], expected[9:], strict=True):
                assert sorted(actual_gt.split("/")) == sorted(expected_gt.split("/"))

    def first_snv(self, contig: str) -> int:
        return next(
            i
            for i, row in enumerate(self.rows)
            if row[0] == contig and len(row[3]) == len(row[4]) == 1
        )


def read_fasta(path: Path) -> dict[str, str]:
    sequences: dict[str, str] = {}
    for line in path.read_bytes().decode("ascii").splitlines():
        if line.startswith(">"):
            name = line[1:]
            sequences[name] = ""
        else:
            sequences[name] += line
    return sequences


def alt_haplotype(sequence: str, row: list[str]) -> str:
    start = int(row[1]) - 1
    ref, alt = row[3:5]
    assert sequence[start : start + len(ref)] == ref
    assert min(len(ref), len(alt)) == 1 and ref[0] == alt[0]
    return sequence[:start] + alt + sequence[start + len(ref) :]


def equivalent_indels(
    sequence: str, haplotype: str, ref_length: int, alt_length: int
) -> Iterator[tuple[int, str, str]]:
    """Enumerate anchored edits by comparing flanking sequences on both chromosomes."""
    for start in range(len(sequence) - ref_length + 1):
        if sequence[:start] != haplotype[:start]:
            break
        ref = sequence[start : start + ref_length]
        alt = haplotype[start : start + alt_length]
        if (
            ref[0] == alt[0]
            and sequence[start + ref_length :] == haplotype[start + alt_length :]
        ):
            yield start + 1, ref, alt
