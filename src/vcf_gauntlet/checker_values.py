"""Check genotype and INFO values using their record and header declarations."""

import re

from .checker_types import Finding

_DATE = re.compile(rb"[0-9]{1,2}-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)")
_AFTER_GT = re.compile(rb":[^\t]*")
_ALLELE_SEPARATOR = re.compile(rb"[/|]")


def _genotype_alphabet(alt_count: int) -> bytes:
    """Classify bytes as a permitted digit/dot, a separator or another byte."""
    table = bytearray(b"!" * 256)
    for c in b"." + b"0123456789"[: alt_count + 1]:
        table[c] = ord("a")
    for c in b"/|\t":
        table[c] = ord("/")
    return bytes(table)


_ALPHABETS = tuple(_genotype_alphabet(k) for k in range(10))


def _alt_description(n: int) -> str:
    if n == 0:
        return "no ALT allele"
    return "1 ALT allele" if n == 1 else f"{n} ALT alleles"


def _out_of_range(allele: bytes, limit: bytes) -> bool:
    # Compare decimal digits directly, including values beyond int's digit limit.
    if not allele.isdigit():
        return False
    digits = allele.lstrip(b"0")
    return (len(digits), digits) > (len(limit), limit)


def check_genotypes(
    samples: bytes,
    fmt: bytes,
    names: list[str],
    alt_count: int,
    chrom: str,
    pos: int,
    line: int,
    findings: dict[str, Finding],
) -> None:
    genotypes = samples if fmt == b"GT" else _AFTER_GT.sub(b"", samples)
    if 1 <= alt_count <= 9:
        shape = genotypes.translate(_ALPHABETS[alt_count])
        # An empty allele can balance a multi-digit allele in the length test.
        # Reject adjacent digit positions from the fast path in that case too.
        if (
            b"!" not in shape
            and len(shape) == 2 * shape.count(b"/") + 1
            and b"aa" not in shape
        ):
            return
    possible_date = b"-" in genotypes and genotypes.lower() != genotypes
    if not alt_count and not possible_date:
        return
    limit = str(alt_count).encode("ascii")
    for i, sample in enumerate(genotypes.split(b"\t")):
        gt = sample.partition(b":")[0]
        if possible_date and _DATE.fullmatch(gt):
            defect = "VG021"
        elif alt_count and any(
            _out_of_range(a, limit) for a in _ALLELE_SEPARATOR.split(gt)
        ):
            defect = "VG022"
        else:
            continue
        name = names[i] if i < len(names) and names[i] else f"column {i + 10}"
        evidence = (
            f"Line {line}: {chrom}:{pos}, sample {name}: {gt.decode(errors='replace')}."
        )
        if defect == "VG022":
            evidence += f" The record has {_alt_description(alt_count)}."
        findings[defect].add(evidence)


def info_number(attrs: dict[bytes, bytes]) -> bytes | None:
    """Retain the original Number text for eligible numeric INFO fields."""
    number = attrs.get(b"Number", b"")
    if attrs.get(b"Type") in (b"Integer", b"Float") and (
        number in (b"A", b"R") or (number.isdigit() and number.strip(b"0"))
    ):
        return number
    return None


def wrong_value_count(value_count: int, number: bytes, alt_count: int) -> bool:
    if number == b"A":
        return value_count != alt_count
    if number == b"R":
        return value_count != alt_count + 1
    return number.lstrip(b"0") != str(value_count).encode("ascii")


def value_count_evidence(
    chrom: str, pos: int, line: int, key: str, n: int, number: bytes, alt_count: int
) -> str:
    values = "1 value" if n == 1 else f"{n} values"
    detail = f"Its ##INFO line says Number={number.decode('ascii')}"
    if number in (b"A", b"R"):
        detail += f" and the record has {_alt_description(alt_count)}"
    return f"Line {line}: {chrom}:{pos} INFO {key} has {values}. {detail}."
