"""Small shared types for the streaming VCF checker."""

import re
from dataclasses import dataclass, field

_PLAIN = re.compile("[ACGTNacgtn]+")


def plain(allele: str) -> bool:
    return _PLAIN.fullmatch(allele) is not None


def twin(name: str) -> str:
    if name == "MT":
        return "chrM"
    if name == "chrM":
        return "MT"
    return name[3:] if name.startswith("chr") else "chr" + name


@dataclass
class Finding:
    count: int = 0
    evidence: list[str] = field(default_factory=list)
    reason: str | None = None

    def add(self, statement: str, count: int = 1) -> None:
        self.count += count
        if len(self.evidence) < 5:
            self.evidence.append(statement)


@dataclass
class Scan:
    records: int = 0
    samples: int = 0
    unreadable_lines: int = 0
    findings: dict[str, Finding] = field(
        default_factory=lambda: {f"VG{i:03}": Finding() for i in range(1, 24)}
    )
