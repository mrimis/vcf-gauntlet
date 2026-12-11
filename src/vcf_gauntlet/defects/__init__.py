"""One pure injector per stable defect ID. Each takes the clean base and reference."""

import re
from collections.abc import Callable, Iterator

from ..reference import REPEATS

_CONTIG = b"##contig=<ID="
_ALIASES = {b"chr1": b"1", b"chr2": b"2", b"chr3": b"3", b"chrX": b"X", b"chrM": b"MT"}


def _renamed_record(line: bytes) -> bytes:
    name, tab, rest = line.partition(b"\t")
    return _ALIASES[name] + tab + rest


def rename_contigs(base: bytes, reference: dict[str, str]) -> bytes:
    """VG001. Replace only the contig ID in declarations and CHROM in records."""
    lines = base.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith(_CONTIG):
            name, comma, rest = line[len(_CONTIG) :].partition(b",")
            lines[i] = _CONTIG + _ALIASES[name] + comma + rest
        elif not line.startswith(b"#"):
            lines[i] = _renamed_record(line)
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


def _contig_records(
    lines: list[bytes], contig: bytes
) -> Iterator[tuple[int, list[bytes]]]:
    for index, line in enumerate(lines):
        if line.startswith(contig + b"\t"):
            yield index, line.removesuffix(b"\n").split(b"\t")


def _first_snv(lines: list[bytes], contig: bytes) -> tuple[int, list[bytes]]:
    """Find the first biallelic SNV on the selected contig."""
    for index, fields in _contig_records(lines, contig):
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


def rename_record_contigs(base: bytes, reference: dict[str, str]) -> bytes:
    """VG009. Rename CHROM in every record while retaining all headers."""
    return b"".join(
        line if line.startswith(b"#") else _renamed_record(line)
        for line in base.splitlines(keepends=True)
    )


def increase_contig_lengths(base: bytes, reference: dict[str, str]) -> bytes:
    """VG010. Declare each contig 1000 bases longer than its reference sequence."""
    lines = base.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith(_CONTIG):
            name = line[len(_CONTIG) :].partition(b",")[0].decode("ascii")
            length = str(len(reference[name]) + 1000).encode("ascii")
            lines[i] = re.sub(rb"(?<=,length=)[0-9]+(?=[,>])", length, line, count=1)
    return b"".join(lines)


def remove_info_dp_declaration(base: bytes, reference: dict[str, str]) -> bytes:
    """VG011. Remove the header declaration for INFO/DP."""
    return b"".join(
        line
        for line in base.splitlines(keepends=True)
        if not line.startswith(b"##INFO=<ID=DP,")
    )


def interleave_contig_blocks(base: bytes, reference: dict[str, str]) -> bytes:
    """VG012. Move the final chr1 record directly after the first chr2 record."""
    lines = base.splitlines(keepends=True)
    last_chr1 = max(i for i, _ in _contig_records(lines, b"chr1"))
    moved = lines.pop(last_chr1)
    first_chr2, _ = next(_contig_records(lines, b"chr2"))
    lines.insert(first_chr2 + 1, moved)
    return b"".join(lines)


def duplicate_record(base: bytes, reference: dict[str, str]) -> bytes:
    """VG013. Repeat the first chr3 record, retaining its original bytes."""
    lines = base.splitlines(keepends=True)
    index, _ = next(_contig_records(lines, b"chr3"))
    lines.insert(index + 1, lines[index])
    return b"".join(lines)


def complement_snv(base: bytes, reference: dict[str, str]) -> bytes:
    """VG014. Complement the first chr2 SNV with non-complementary alleles."""
    lines = base.splitlines(keepends=True)
    complement = bytes.maketrans(b"ACGT", b"TGCA")
    for index, fields in _contig_records(lines, b"chr2"):
        ref, alt = fields[3:5]
        if len(ref) == len(alt) == 1 and ref.translate(complement) != alt:
            fields[3], fields[4] = ref.translate(complement), alt.translate(complement)
            lines[index] = b"\t".join(fields) + b"\n"
            return b"".join(lines)
    raise ValueError(
        "VG014 requires a biallelic chr2 SNV with non-complementary alleles"
    )


def zero_base_positions(base: bytes, reference: dict[str, str]) -> bytes:
    """VG015. Subtract one from every chr3 POS field."""
    lines = base.splitlines(keepends=True)
    for index, fields in _contig_records(lines, b"chr3"):
        fields[1] = str(int(fields[1]) - 1).encode("ascii")
        lines[index] = b"\t".join(fields) + b"\n"
    return b"".join(lines)


def _split_multiallelic(base: bytes, other_alt: bytes) -> bytes:
    lines = []
    for line in base.splitlines(keepends=True):
        if line.startswith(b"#"):
            lines.append(line)
            continue
        fields = line.removesuffix(b"\n").split(b"\t")
        alts = fields[4].split(b",")
        if len(alts) == 1:
            lines.append(line)
            continue
        genotypes = [gt.split(b"/") for gt in fields[9:]]
        for index, alt in enumerate(alts, start=1):
            recode = {b"0": b"0", str(index).encode("ascii"): b"1"}
            fields[4] = alt
            fields[9:] = [
                b"/".join(recode.get(allele, other_alt) for allele in pair)
                for pair in genotypes
            ]
            lines.append(b"\t".join(fields) + b"\n")
    return b"".join(lines)


def split_other_alleles_as_reference(base: bytes, reference: dict[str, str]) -> bytes:
    """VG016. Split each multi-allelic site and encode the other ALTs as 0."""
    return _split_multiallelic(base, b"0")


def split_other_alleles_as_missing(base: bytes, reference: dict[str, str]) -> bytes:
    """VG017. Split each multi-allelic site and encode the other ALTs as missing."""
    return _split_multiallelic(base, b".")


def pad_insertion(base: bytes, reference: dict[str, str]) -> bytes:
    """VG018. Append the next reference base to both alleles of the first chr2 insertion."""
    lines = base.splitlines(keepends=True)
    for index, fields in _contig_records(lines, b"chr2"):
        ref, alt = fields[3:5]
        if b"," not in alt and len(ref) == 1 and len(alt) > 1:
            after_anchor = reference["chr2"][int(fields[1])].encode("ascii")
            fields[3], fields[4] = ref + after_anchor, alt + after_anchor
            lines[index] = b"\t".join(fields) + b"\n"
            return b"".join(lines)
    raise ValueError("VG018 requires a biallelic insertion on chr2")


def lowercase_snv(base: bytes, reference: dict[str, str]) -> bytes:
    """VG019. Lowercase both alleles of the first biallelic SNV on chr1."""
    lines = base.splitlines(keepends=True)
    index, fields = _first_snv(lines, b"chr1")
    fields[3], fields[4] = fields[3].lower(), fields[4].lower()
    lines[index] = b"\t".join(fields) + b"\n"
    return b"".join(lines)


def omit_final_lf(base: bytes, reference: dict[str, str]) -> bytes:
    """VG020. Omit the LF following the last data record."""
    return base.removesuffix(b"\n")


def write_genotypes_as_dates(base: bytes, reference: dict[str, str]) -> bytes:
    """VG021. Write month/day genotypes with an English month abbreviation."""
    months = b"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    lines = base.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith(b"#"):
            continue
        fields = line.removesuffix(b"\n").split(b"\t")
        for column in range(9, len(fields)):
            match = re.fullmatch(rb"([0-9]+)/([0-9]+)", fields[column])
            if match:
                month, day = map(int, match.groups())
                if 1 <= month <= 12 and 1 <= day <= 28:
                    fields[column] = str(day).encode("ascii") + b"-" + months[month - 1]
        lines[index] = b"\t".join(fields) + b"\n"
    return b"".join(lines)


def use_unlisted_allele(base: bytes, reference: dict[str, str]) -> bytes:
    """VG022. Set the first sample at the first biallelic chr2 SNV to 0/2."""
    lines = base.splitlines(keepends=True)
    index, fields = _first_snv(lines, b"chr2")
    fields[9] = b"0/2"
    lines[index] = b"\t".join(fields) + b"\n"
    return b"".join(lines)


def duplicate_info_depth(base: bytes, reference: dict[str, str]) -> bytes:
    """VG023. Give INFO/DP its value twice at the first multi-allelic site."""
    lines = base.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith(b"#"):
            continue
        fields = line.split(b"\t")
        if b"," in fields[4]:
            info = fields[7].split(b";")
            for key_index, item in enumerate(info):
                if item.startswith(b"DP="):
                    info[key_index] = item + b"," + item.removeprefix(b"DP=")
                    fields[7] = b";".join(info)
                    lines[index] = b"\t".join(fields)
                    return b"".join(lines)
            break
    raise ValueError("VG023 requires INFO/DP at the first multi-allelic site")


INJECTORS: dict[str, Callable[[bytes, dict[str, str]], bytes]] = {
    "VG001": rename_contigs,
    "VG002": remove_contig_declarations,
    "VG003": reorder_contigs,
    "VG004": swap_adjacent_records,
    "VG005": swap_ref_alt,
    "VG006": replace_ref,
    "VG007": right_align_repeat_indels,
    "VG008": crlf_endings,
    "VG009": rename_record_contigs,
    "VG010": increase_contig_lengths,
    "VG011": remove_info_dp_declaration,
    "VG012": interleave_contig_blocks,
    "VG013": duplicate_record,
    "VG014": complement_snv,
    "VG015": zero_base_positions,
    "VG016": split_other_alleles_as_reference,
    "VG017": split_other_alleles_as_missing,
    "VG018": pad_insertion,
    "VG019": lowercase_snv,
    "VG020": omit_final_lf,
    "VG021": write_genotypes_as_dates,
    "VG022": use_unlisted_allele,
    "VG023": duplicate_info_depth,
}
