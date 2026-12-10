"""Describe the fixes made across rounds and the findings in the verified output."""

from collections.abc import Mapping
from pathlib import Path
from typing import TypedDict

from . import CITATION_URL, __version__
from .check_report import (
    Citation,
    RepairSummary,
    Report,
    citation,
    none_found_text,
    reference_line,
    repairs_line,
    result_text,
)

BREAKEND_REASON = "The file has breakend alleles. They hold contig names, so the fixer changed no contig name."
TWIN_REASON = "A contig name and its twin both occur in the file, so the fixer changed no contig name."
NO_REFERENCE_REASON = (
    "The fixer needs a reference for this. Run it again with --reference."
)
MISMATCH_REASON = "Records of the file differ from this reference, so the fixer took no contig lengths from it."
NO_COMPARISON_REASON = "No record could be compared with this reference, so the fixer took no contig lengths from it."

_NOTE = "  Note: the first check did not find this defect. It showed after another fix."
_VERIFIED = "Verified: the fixer read its output back. Apart from the fixes listed above, every record line is the same as in the input."
_UNCHANGED = "Nothing was changed. The output holds the same lines as the input."
_LIMITS = (
    "Limits: the fixer repairs only what it can repair without changing a position, an allele or a genotype. "
    "The check after the fix looks for the defects of the catalogue and for nothing else. "
    "A file without a finding can still have other problems."
)

_DONE = {
    "VG003": "The contigs were put into the order of the reference.",
    "VG004": "The records of each contig were sorted by POS.",
    "VG012": "The records of each contig were put into one block.",
    "VG020": "A line feed was added after the last line.",
}
_COUNTED = {
    "VG001": (
        "1 contig name was changed to the name that the reference uses, in the ##contig lines and in the CHROM column.",
        "{n} contig names were changed to the names that the reference uses, in the ##contig lines and in the CHROM column.",
    ),
    "VG002": (
        "1 ##contig line was written from the reference.",
        "{n} ##contig lines were written from the reference.",
    ),
    "VG008": (
        "1 line now ends with a line feed alone.",
        "{n} lines now end with a line feed alone.",
    ),
    "VG009": (
        "1 record got the contig name that the ##contig lines use.",
        "{n} records got the contig name that the ##contig lines use.",
    ),
    "VG010": (
        "1 ##contig line got the length from the reference.",
        "{n} ##contig lines got the length from the reference.",
    ),
    "VG013": (
        "1 exact copy of a record line was dropped.",
        "{n} exact copies of a record line were dropped.",
    ),
    "VG019": (
        "1 record got its bases in upper case.",
        "{n} records got their bases in upper case.",
    ),
}


class _Fixed(TypedDict):
    id: str
    title: str
    count: int
    unit: str
    done: str
    new: bool


class _NotFixed(TypedDict):
    id: str
    title: str
    count: int
    unit: str
    reason: str
    new: bool
    url: str
    repairs: list[RepairSummary]


class FixReport(TypedDict):
    tool: str
    version: str
    command: str
    file: str
    reference: str | None
    output: str
    format: str
    rounds: int
    records_in: int
    records_out: int
    dropped_copies: int
    unreadable_lines: int
    fixed: list[_Fixed]
    not_fixed: list[_NotFixed]
    before: Report
    after: Report
    citation: Citation


def _done(defect: str, changes: int | None) -> str:
    if changes is None:
        return "The defect is not found any more after the fixes above."
    if defect in _DONE:
        return _DONE[defect]
    one, many = _COUNTED[defect]
    return one if changes == 1 else many.format(n=changes)


def build_fix_report(
    path: Path,
    out: Path,
    reference: Path | None,
    *,
    before: Report,
    after: Report,
    rounds: int,
    first_counts: Mapping[str, int],
    applied: Mapping[str, int],
    held: Mapping[str, str],
) -> FixReport:
    """Join reports from the first and final scans with repairs that changed bytes."""
    initial = {d["id"] for d in before["defects"] if d["status"] == "found"}
    fixed: list[_Fixed] = []
    not_fixed: list[_NotFixed] = []
    for d in after["defects"]:
        key = d["id"]
        if d["status"] == "found":
            if key in held:
                reason = held[key]
            elif key == "VG013":
                reason = "The copies differ in another column. The fixer drops exact copies only."
            elif d["fixable"]:
                reason = "The defect is still found after the fix."
            else:
                reason = d["fix"]
            not_fixed.append(
                _NotFixed(
                    id=key,
                    title=d["title"],
                    count=d["count"],
                    unit=d["unit"],
                    reason=reason,
                    new=key not in initial,
                    url=d["url"],
                    repairs=d["repairs"],
                )
            )
        elif key in initial or key in applied:
            fixed.append(
                _Fixed(
                    id=key,
                    title=d["title"],
                    count=first_counts[key],
                    unit=d["unit"],
                    done=_done(key, applied.get(key)),
                    new=key not in initial,
                )
            )

    total = len(after["defects"])
    skipped = sum(d["status"] == "not_checked" for d in after["defects"])
    methods = [
        f"The VCF file was passed through the fixer of vcf-gauntlet {__version__} ({CITATION_URL}).",
        f"The fixer repaired {len(fixed)} of the {total} catalogued defects: {', '.join(d['id'] for d in fixed)}."
        if fixed
        else "The fixer repaired no defect.",
        f"The output file still had {len(not_fixed)} of the catalogued defects: {', '.join(d['id'] for d in not_fixed)}."
        if not_fixed
        else "The check of the output file found " + none_found_text(total, skipped),
    ]
    return FixReport(
        tool="vcf-gauntlet",
        version=__version__,
        command="fix",
        file=path.name,
        reference=reference.name if reference is not None else None,
        output=out.name,
        format="BGZF" if out.name.endswith((".gz", ".bgz")) else "plain text",
        rounds=rounds,
        records_in=before["records"],
        records_out=after["records"],
        dropped_copies=applied.get("VG013", 0),
        unreadable_lines=before["unreadable_lines"],
        fixed=fixed,
        not_fixed=not_fixed,
        before=before,
        after=after,
        citation=citation(methods, total, skipped),
    )


def render_fix_report(report: FixReport) -> str:
    before, after = report["before"], report["after"]
    lines = [
        f"vcf-gauntlet fix, version {report['version']}",
        f"File: {report['file']} ({report['records_in']} records, {before['samples']} samples)",
        reference_line(before),
        f"Output: {report['output']} ({report['format']}, {report['records_out']} records)",
    ]
    if n := report["unreadable_lines"]:
        lines.append(f"Unreadable lines: {n}")
    lines.extend(
        [
            "",
            f"BEFORE: {result_text(before)}.",
            f"AFTER: {result_text(after)} in the output.",
            "",
        ]
    )
    if report["fixed"]:
        lines.append("FIXED")
        for fixed in report["fixed"]:
            lines.extend(
                [
                    f"{fixed['id']}  {fixed['title']}",
                    f"  Found: {fixed['count']} ({fixed['unit']})",
                    "  Done: " + fixed["done"],
                ]
            )
            if fixed["new"]:
                lines.append(_NOTE)
            lines.append("")
    if report["not_fixed"]:
        lines.append("NOT FIXED")
        for remaining in report["not_fixed"]:
            lines.extend(
                [
                    f"{remaining['id']}  {remaining['title']}",
                    f"  Found: {remaining['count']} ({remaining['unit']})",
                    "  Why: " + remaining["reason"],
                ]
            )
            if remaining["new"]:
                lines.append(_NOTE)
            lines.extend(
                [repairs_line(remaining["repairs"]), "  More: " + remaining["url"], ""]
            )
    skipped = [d for d in after["defects"] if d["status"] == "not_checked"]
    if skipped:
        lines.append(f"NOT CHECKED ({len(skipped)})")
        lines.extend(f"  {d['id']}  {d['title']}: {d['reason']}" for d in skipped)
        lines.append("")
    lines.extend(
        [
            _VERIFIED if report["rounds"] else _UNCHANGED,
            "Cite: " + report["citation"]["cite"],
            "For a methods section: " + report["citation"]["methods"],
            _LIMITS,
        ]
    )
    return "\n".join(lines) + "\n"
