"""Compare the record fields and ordered contig declarations of VCF outputs."""

import re
from dataclasses import dataclass
from hashlib import sha256

_CONTIG = b"##contig=<"
_ATTRIBUTE = re.compile(rb'(?:^|,)([^,="]+)=("(?:[^"\\]|\\.)*"|[^,"]*)(?=,|$)')
_Contig = tuple[bytes | None, bytes | None]


def declaration_attributes(line: bytes) -> dict[bytes, bytes]:
    """Read the attributes of a structured VCF header declaration."""
    # The final closing bracket ends the declaration even when the input has
    # CRLF, or a quoted attribute contains commas or ">" characters.
    body, _, _ = line.partition(b"<")[2].rpartition(b">")
    attrs = {}
    for match in _ATTRIBUTE.finditer(body):
        key, value = match.groups()
        if value.startswith(b'"'):
            value = re.sub(rb'\\(["\\])', rb"\1", value[1:-1])
        attrs[key] = value
    return attrs


def declaration_id_length(line: bytes) -> _Contig:
    """Read ID and optional length from a structured VCF header declaration."""
    attrs = declaration_attributes(line)
    return attrs.get(b"ID"), attrs.get(b"length")


@dataclass
class _Projection:
    records: list[bytes]
    contigs: list[_Contig]

    @classmethod
    def parse(cls, data: bytes) -> "_Projection":
        lines = data.split(b"\n")
        if not lines[-1]:
            lines.pop()  # Empty file, or sentinel after the last LF.
        records = [line for line in lines if not line.startswith(b"#")]
        contigs = [
            declaration_id_length(line) for line in lines if line.startswith(_CONTIG)
        ]
        return cls(records, contigs)

    def digest(self) -> str:
        """Hash ordered contig attributes, then raw record bytes excluding LF.

        Each contig starts with ASCII C. Its ID and length each use a minus
        for missing, or a plus followed by eight-byte big-endian byte length
        and the attribute bytes. Each record starts with ASCII R followed by
        the same eight-byte length and the unmodified bytes (including any CR).
        """
        digest = sha256()
        for contig in self.contigs:
            digest.update(b"C")
            for value in contig:
                if value is None:
                    digest.update(b"-")
                else:
                    digest.update(b"+" + len(value).to_bytes(8, "big") + value)
        for line in self.records:
            digest.update(b"R" + len(line).to_bytes(8, "big") + line)
        return digest.hexdigest()


def _order_unphased_gt(line: bytes) -> bytes:
    # Keep CR attached to the same row, including when its final token is GT.
    cr = b"\r" if line.endswith(b"\r") else b""
    fields = line.removesuffix(cr).split(b"\t")
    if len(fields) < 10:
        return line
    keys = fields[8].split(b":")
    if b"GT" not in keys:
        return line
    gt_index = keys.index(b"GT")
    for i in range(9, len(fields)):
        sample = fields[i].split(b":")
        if gt_index >= len(sample):
            continue
        pair = sample[gt_index].split(b"/")
        if len(pair) == 2 and all(a == b"." or a.isdigit() for a in pair):
            sample[gt_index] = b"/".join(sorted(pair))
            fields[i] = b":".join(sample)
    return b"\t".join(fields) + cr


def _core(ordered_gt_line: bytes) -> tuple[bytes, ...] | None:
    """Extract the ordered variant and sample fields, retaining CR within GT."""
    fields = ordered_gt_line.split(b"\t")
    if len(fields) < 8:
        return None
    core = [fields[0], fields[1], fields[3], fields[4]]
    if len(fields) > 9:
        keys = fields[8].split(b":")
        if b"GT" not in keys:
            return None
        gt_index = keys.index(b"GT")
        for sample in fields[9:]:
            values = sample.split(b":")
            if gt_index >= len(values):
                return None
            core.append(values[gt_index])
    return tuple(core)


def _records_vs(actual: list[bytes], expected: list[bytes]) -> str:
    if actual == expected:
        return "identical"
    if len(actual) != len(expected):
        return "different"
    normalized = [
        (_order_unphased_gt(a), _order_unphased_gt(b))
        for a, b in zip(actual, expected, strict=True)
    ]
    if all(a == b for a, b in normalized):
        return "equivalent"
    for a, b in normalized:
        key = _core(a)
        if key is None or key != _core(b):
            return "different"
    return "core"


def compare_output(
    data: bytes,
    input_data: bytes,
    base_data: bytes,
    clean_run: bytes | None = None,
) -> tuple[str, dict[str, object]]:
    """Check full matches before variant cores. Supply a clean run only for defects."""
    actual = _Projection.parse(data)
    original = _Projection.parse(input_data)
    base = _Projection.parse(base_data)
    records_input = _records_vs(actual.records, original.records)
    records_base = _records_vs(actual.records, base.records)
    contigs_input = actual.contigs == original.contigs
    contigs_base = actual.contigs == base.contigs
    records_clean = None
    contigs_clean = None
    if clean_run is not None:
        clean = _Projection.parse(clean_run)
        records_clean = _records_vs(actual.records, clean.records)
        contigs_clean = actual.contigs == clean.contigs

    full = ("identical", "equivalent")
    if records_input in full and contigs_input:
        result = "equals_input"
    elif records_base in full and contigs_base:
        result = "equals_base"
    elif records_clean in full and contigs_clean:
        result = "equals_clean_run"
    elif records_input != "different":
        result = "core_input"
    elif records_base != "different":
        result = "core_base"
    else:
        result = "differs"
    return result, {
        "record_count": len(actual.records),
        "records_vs_input": records_input,
        "records_vs_base": records_base,
        "records_vs_clean_run": records_clean,
        "contigs_vs_input": contigs_input,
        "contigs_vs_base": contigs_base,
        "contigs_vs_clean_run": contigs_clean,
        "comparison_sha256": actual.digest(),
    }


def input_record_count(contents: bytes) -> int:
    """Count record lines in a corpus VCF for reports and file pages."""
    return sum(
        1 for line in contents.splitlines() if line and not line.startswith(b"#")
    )
