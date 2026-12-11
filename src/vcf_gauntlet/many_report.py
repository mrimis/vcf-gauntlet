"""Summaries of the checks on a group of files, for people and for MultiQC."""

from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import TypedDict

from . import CITATION_URL, __version__
from .catalogue import Defect, bundled_catalogue
from .check_report import Report, cite_text
from .repair_pages import SITE


class Finding(TypedDict):
    status: str
    count: int


class FileRow(TypedDict):
    name: str
    file: str
    status: str
    reason: str | None
    records: int | None
    samples: int | None
    unreadable_lines: int | None
    found: int | None
    not_checked: int | None
    defects: dict[str, Finding] | None
    report: str | None


class DefectTotal(TypedDict):
    id: str
    title: str
    url: str
    files: int


class ManyCitation(TypedDict):
    cite: str
    methods: str | None


class ManyReport(TypedDict):
    tool: str
    version: str
    command: str
    reference: str | None
    files: int
    read: int
    not_read: int
    with_defects: int
    with_unreadable_lines: int
    defects: list[DefectTotal]
    results: list[FileRow]
    citation: ManyCitation


def _entries() -> list[Defect]:
    return sorted(bundled_catalogue(), key=lambda entry: int(entry.id[2:]))


def checked_row(name: str, file: str, report: Report) -> FileRow:
    return FileRow(
        name=name,
        file=file,
        status="checked",
        reason=None,
        records=report["records"],
        samples=report["samples"],
        unreadable_lines=report["unreadable_lines"],
        found=report["found"],
        not_checked=sum(d["status"] == "not_checked" for d in report["defects"]),
        defects={
            d["id"]: Finding(status=d["status"], count=d["count"])
            for d in report["defects"]
        },
        report=f"reports/{name}.txt",
    )


def unread_row(name: str, file: str, reason: str) -> FileRow:
    return FileRow(
        name=name,
        file=file,
        status="not_read",
        reason=reason,
        records=None,
        samples=None,
        unreadable_lines=None,
        found=None,
        not_checked=None,
        defects=None,
        report=None,
    )


def _found_ids(row: FileRow) -> list[str]:
    return [
        id_
        for id_, finding in (row["defects"] or {}).items()
        if finding["status"] == "found"
    ]


def _files(number: int) -> str:
    return f"{number} file" if number == 1 else f"{number} files"


def _methods(
    read: int, found: int, skipped: int, total: int, reference: Path | None
) -> str | None:
    if not read:
        return None
    subject = "1 VCF file was" if read == 1 else f"{read} VCF files were"
    sentences = [
        f"{subject} checked with vcf-gauntlet {__version__} ({CITATION_URL}).",
        f"{_files(found)} had at least one of its {total} catalogued defects."
        if found
        else f"No file had one of its {total} catalogued defects.",
    ]
    if reference is None:
        sentences.append(
            "No reference was given, so the checks that need one did not run."
        )
    if skipped:
        sentences.append(f"{_files(skipped)} could not be read.")
    return " ".join(sentences)


def summarize(rows: list[FileRow], reference: Path | None) -> ManyReport:
    counts = Counter(id_ for row in rows for id_ in _found_ids(row))
    totals = [
        DefectTotal(
            id=d.id, title=d.title, url=f"{SITE}defects/{d.id}.html", files=counts[d.id]
        )
        for d in _entries()
    ]
    read = sum(row["status"] == "checked" for row in rows)
    found = sum(bool(row["found"]) for row in rows)
    skipped = len(rows) - read
    return ManyReport(
        tool="vcf-gauntlet",
        version=__version__,
        command="check-many",
        reference=reference.name if reference is not None else None,
        files=len(rows),
        read=read,
        not_read=skipped,
        with_defects=found,
        with_unreadable_lines=sum(bool(row["unreadable_lines"]) for row in rows),
        defects=totals,
        results=rows,
        citation=ManyCitation(
            cite=cite_text(),
            methods=_methods(read, found, skipped, len(totals), reference),
        ),
    )


def _result(report: ManyReport) -> str:
    read, found, skipped = report["read"], report["with_defects"], report["not_read"]
    if not read:
        return "RESULT: no file could be read."
    subject = "known defects found" if found else "no known defect found"
    if read == 1:
        group = "the file"
    elif found:
        group = f"{found} of {read} files"
    else:
        group = _files(read)
    suffix = f" {_files(skipped)} could not be read." if skipped else ""
    return f"RESULT: {subject} in {group}.{suffix}"


def _file_section(heading: str, items: list[str]) -> list[str]:
    if not items:
        return []
    lines = [f"{heading} ({len(items)})", *items[:20]]
    if len(items) > 20:
        lines.append(f"  and {len(items) - 20} more. summary.tsv lists every file.")
    return [*lines, ""]


def render_many(report: ManyReport, out: Path) -> str:
    reference = (
        report["reference"] or "none given. The checks that need one did not run."
    )
    lines = [
        f"vcf-gauntlet check-many, version {report['version']}",
        f"Files: {report['files']}",
        f"Reference: {reference}",
    ]
    if number := report["with_unreadable_lines"]:
        lines.append(
            f"Unreadable lines: in {_files(number)}. summary.tsv has the number for each file."
        )
    lines.extend(["", _result(report), ""])
    found = [entry for entry in report["defects"] if entry["files"]]
    if found:
        lines.append(f"DEFECTS FOUND ({len(found)})")
        lines.extend(f"  {d['id']}  {d['title']}: {_files(d['files'])}" for d in found)
        lines.append("")
    lines.extend(
        _file_section(
            "FILES WITH A DEFECT",
            [
                f"  {row['name']}: {' '.join(_found_ids(row))}"
                for row in report["results"]
                if row["found"]
            ],
        )
    )
    lines.extend(
        _file_section(
            "NOT READ",
            [
                f"  {row['name']}: {row['reason']}"
                for row in report["results"]
                if row["status"] == "not_read"
            ],
        )
    )
    count = report["read"]
    unit = "report" if count == 1 else "reports"
    lines.extend(
        [
            f"Written to {out}: summary.tsv, summary.json, vcf-gauntlet_mqc.json and {count} {unit} in the folder reports",
            "Cite: " + report["citation"]["cite"],
        ]
    )
    if methods := report["citation"]["methods"]:
        lines.append("For a methods section: " + methods)
    lines.append(
        "Limits: the check looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems."
    )
    return "\n".join(lines) + "\n"


def _checked_counts(row: FileRow) -> dict[str, int]:
    return {
        id_: d["count"]
        for id_, d in (row["defects"] or {}).items()
        if d["status"] != "not_checked"
    }


def _tsv_line(values: Iterable[object]) -> str:
    return "\t".join(
        ""
        if cell is None
        else str(cell).replace("\t", " ").replace("\r", " ").replace("\n", " ")
        for cell in values
    )


def render_tsv(report: ManyReport) -> str:
    fields = (
        "name",
        "file",
        "status",
        "reason",
        "records",
        "samples",
        "unreadable_lines",
        "found",
        "not_checked",
    )
    ids = [entry["id"] for entry in report["defects"]]
    lines = [_tsv_line((*fields, *ids))]
    for row in report["results"]:
        counts = _checked_counts(row)
        lines.append(
            _tsv_line(
                [*(row.get(name) for name in fields), *(counts.get(id_) for id_ in ids)]
            )
        )
    return "\n".join(lines) + "\n"


def _hidden_column(title: str, description: str) -> dict[str, object]:
    return {
        "title": title,
        "description": description,
        "min": 0,
        "format": "{:,.0f}",
        "hidden": True,
    }


def multiqc_table(rows: list[FileRow]) -> dict[str, object]:
    headers: dict[str, dict[str, object]] = {
        "found": {
            "title": "Defects found",
            "description": "Number of known defects found in the file",
            "min": 0,
            "scale": "OrRd",
            "format": "{:,.0f}",
        },
        "result": {"title": "Result", "description": "IDs of the defects found"},
        "not_checked": {
            "title": "Not checked",
            "description": "Number of checks that did not run, for example without a reference",
            "min": 0,
            "scale": "Greys",
            "format": "{:,.0f}",
        },
        "records": _hidden_column("Records", "Number of records in the file"),
        "samples": _hidden_column("Samples", "Number of samples in the file"),
        "unreadable_lines": _hidden_column(
            "Unreadable lines",
            "Number of lines after the header that could not be read as records",
        ),
    }
    headers.update({d.id: _hidden_column(d.id, d.title) for d in _entries()})
    data: dict[str, dict[str, object]] = {}
    for row in rows:
        if row["status"] == "not_read":
            data[row["name"]] = {"result": "file not read"}
        else:
            data[row["name"]] = {
                "found": row["found"],
                "result": " ".join(_found_ids(row)) or "none found",
                "not_checked": row["not_checked"],
                "records": row["records"],
                "samples": row["samples"],
                "unreadable_lines": row["unreadable_lines"],
                **_checked_counts(row),
            }
    return {
        "id": "vcf_gauntlet",
        "section_name": "vcf-gauntlet",
        "description": f"Known defects that vcf-gauntlet {__version__} looked for in each VCF file. The table shows how many it found and which. Each ID has a page with test files and recorded tool results.",
        "section_href": SITE,
        "plot_type": "table",
        "pconfig": {
            "id": "vcf_gauntlet_table",
            "title": "vcf-gauntlet: known defects in each VCF file",
            "col1_header": "File",
        },
        "headers": headers,
        "data": data,
    }
