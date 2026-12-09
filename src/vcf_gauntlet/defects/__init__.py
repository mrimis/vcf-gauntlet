"""One pure injector per stable defect ID. Each takes the clean base and reference."""

from collections.abc import Callable

from ..reference import REPEATS

_CONTIG = b"##contig=<ID="
_ALIASES = {b"chr1": b"1", b"chr2": b"2", b"chr3": b"3", b"chrX": b"X", b"chrM": b"MT"}


def rename_contigs(base: bytes, reference: dict[str, str]) -> bytes:
    """VG001. Replace only the contig ID in declarations and CHROM in records."""
    lines = base.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith(_CONTIG):
            name, comma, rest = line[len(_CONTIG) :].partition(b",")
            lines[i] = _CONTIG + _ALIASES[name] + comma + rest
        elif not line.startswith(b"#"):
            name, tab, rest = line.partition(b"\t")
            lines[i] = _ALIASES[name] + tab + rest
    return b"".join(lines)


def remove_contig_declarations(base: bytes, reference: dict[str, str]) -> bytes:
    """VG002. Drop every contig declaration."""
    return b"".join(
        line for line in base.splitlines(keepends=True) if not line.startswith(_CONTIG)
    )


def reorder_contigs(base: bytes, reference: dict[str, str]) -> bytes:
    """VG003. Move the mitochondrial declaration and record block to the front."""
    lines = base.splitlines(keepends=True)
    header = [line for line in lines if line.startswith(b"#")]
    records = [line for line in lines if not line.startswith(b"#")]
    mitochondrial_header = next(
        line for line in header if line.startswith(_CONTIG + b"chrM,")
    )
    first_contig = next(i for i, line in enumerate(header) if line.startswith(_CONTIG))
    header.remove(mitochondrial_header)
    header.insert(first_contig, mitochondrial_header)
    # Stable sort preserves ascending positions and the order of the other contigs.
    records.sort(key=lambda line: not line.startswith(b"chrM\t"))
    return b"".join(header + records)


def swap_adjacent_records(base: bytes, reference: dict[str, str]) -> bytes:
    """VG004. Exchange the first and second chr2 records byte for byte."""
    lines = base.splitlines(keepends=True)
    chr2_indices = [i for i, line in enumerate(lines) if line.startswith(b"chr2\t")]
    if len(chr2_indices) < 2:
        raise ValueError("VG004 needs at least two chr2 records")
    a, b = chr2_indices[:2]
    lines[a], lines[b] = lines[b], lines[a]
    return b"".join(lines)


def _first_snv(lines: list[bytes], contig: bytes) -> tuple[int, list[bytes]]:
    """Find the first biallelic SNV on the selected contig."""
    for index, line in enumerate(lines):
        if line.startswith(contig + b"\t"):
            fields = line.removesuffix(b"\n").split(b"\t")
            if len(fields[3]) == len(fields[4]) == 1:
                return index, fields
    raise ValueError(f"No biallelic SNV on {contig.decode('ascii')}")


def swap_ref_alt(base: bytes, reference: dict[str, str]) -> bytes:
    """VG005. Swap both alleles and remap the unphased genotype indices."""
    lines = base.splitlines(keepends=True)
    index, fields = _first_snv(lines, b"chr3")
    fields[3], fields[4] = fields[4], fields[3]
    invert = {b"0/0": b"1/1", b"0/1": b"0/1", b"1/0": b"0/1", b"1/1": b"0/0"}
    fields[9:] = [invert[gt] for gt in fields[9:]]
    lines[index] = b"\t".join(fields) + b"\n"
    return b"".join(lines)


def replace_ref(base: bytes, reference: dict[str, str]) -> bytes:
    """VG006. Use the first A/C/G/T base distinct from the reference and ALT."""
    lines = base.splitlines(keepends=True)
    index, fields = _first_snv(lines, b"chrX")
    true_ref = reference["chrX"][int(fields[1]) - 1].encode("ascii")
    fields[3] = next(
        b for b in (b"A", b"C", b"G", b"T") if b not in (true_ref, fields[4])
    )
    lines[index] = b"\t".join(fields) + b"\n"
    return b"".join(lines)


def right_align_repeat_indels(base: bytes, reference: dict[str, str]) -> bytes:
    """VG007. Anchor each repeat indel at its rightmost equivalent position."""
    lines = base.splitlines(keepends=True)
    for repeat in REPEATS:
        prefix = f"{repeat.contig}\t{repeat.start - 1}\t".encode("ascii")
        index = next(
            (i for i, line in enumerate(lines) if line.startswith(prefix)), None
        )
        if index is None:
            raise ValueError(
                f"Missing repeat indel at {repeat.contig}:{repeat.start - 1}"
            )
        fields = lines[index].split(b"\t")
        # Insert after the final unit, or delete that complete unit. The
        # planted right flank differs from the next base in the motif.
        pos = repeat.end - (len(fields[3]) - 1)
        anchor = reference[repeat.contig][pos - 1].encode("ascii")
        unit = repeat.motif.encode("ascii")
        if len(fields[3]) == 1:
            ref, alt = anchor, anchor + unit
        else:
            ref, alt = anchor + unit, anchor
        fields[1], fields[3], fields[4] = str(pos).encode("ascii"), ref, alt
        lines[index] = b"\t".join(fields)
    return b"".join(lines)


def crlf_endings(base: bytes, reference: dict[str, str]) -> bytes:
    """VG008. Convert every LF in the clean base to CRLF."""
    return base.replace(b"\n", b"\r\n")


INJECTORS: dict[str, Callable[[bytes, dict[str, str]], bytes]] = {
    "VG001": rename_contigs,
    "VG002": remove_contig_declarations,
    "VG003": reorder_contigs,
    "VG004": swap_adjacent_records,
    "VG005": swap_ref_alt,
    "VG006": replace_ref,
    "VG007": right_align_repeat_indels,
    "VG008": crlf_endings,
}
