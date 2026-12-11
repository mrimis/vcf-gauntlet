"""Join findings about one input with the published observations of the corpus."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import TypedDict

from . import CITATION_AUTHOR, CITATION_TITLE, CITATION_URL, __version__
from .catalogue import FIXABLE_IDS, Defect, bundled_catalogue
from .checker import scan
from .checker_reference import IndexedFasta
from .repair_results import bundled_results_directory, load_repairs
from .results import GROUP_COUNT_LABELS, GROUP_TITLES, load_results, summary_group

_UNITS = {
    "VG001": "names",
    "VG002": "files",
    "VG003": "lists",
    "VG004": "records",
    "VG005": "records",
    "VG006": "records",
    "VG007": "records",
    "VG008": "lines",
    "VG009": "records",
    "VG010": "lines",
    "VG011": "records",
    "VG012": "records",
    "VG013": "extra copies",
    "VG014": "records",
    "VG015": "contigs",
    "VG016": "sites",
    "VG017": "sites",
    "VG018": "records",
    "VG019": "records",
    "VG020": "files",
    "VG021": "genotypes",
    "VG022": "genotypes",
    "VG023": "records",
}
_LIMITS = (
    "Limits: the check looks for the defects of the catalogue and for nothing else. "
    "A file without a finding can still have other problems. The tool results describe "
    "the test files of the corpus, each with one defect. Your file may behave differently."
)


class RepairSummary(TypedDict):
    id: str
    title: str
    tool: str


class DefectReport(TypedDict):
    id: str
    title: str
    spec_validity: str
    status: str
    reason: str | None
    count: int
    unit: str
    evidence: list[str]
    url: str
    recorded: dict[str, list[str]]
    fixable: bool
    fix: str
    repairs: list[RepairSummary]


class Citation(TypedDict):
    cite: str
    methods: str


class Report(TypedDict):
    tool: str
    version: str
    file: str
    reference: str | None
    records: int
    samples: int
    unreadable_lines: int
    found: int
    defects: list[DefectReport]
    recorded_with: list[str]
    citation: Citation


def none_found_text(total: int, skipped: int) -> str:
    if skipped:
        return (
            f"none of the {total - skipped} catalogued defects that it could look for."
        )
    return f"none of the {total} catalogued defects."


def cite_text() -> str:
    return f"{CITATION_AUTHOR}. {CITATION_TITLE}. Version {__version__}. Zenodo. {CITATION_URL}"


def citation(sentences: list[str], total: int, skipped: int) -> Citation:
    if skipped:
        sentences = [*sentences, f"{skipped} of its {total} checks did not run."]
    return Citation(
        cite=cite_text(),
        methods=" ".join(sentences),
    )


@dataclass
class ReportData:
    entries: list[Defect]
    recorded: dict[str, dict[str, list[str]]]
    versions: list[str]
    repairs: dict[str, list[RepairSummary]]


def load_report_data() -> ReportData:
    directory = bundled_results_directory()
    entries = sorted(bundled_catalogue(), key=lambda entry: int(entry.id[2:]))
    recorded: dict[str, dict[str, list[str]]] = {
        entry.id: {key: [] for key in GROUP_TITLES} for entry in entries
    }
    matrix = load_results(directory)
    for (file, operation), observation in matrix.rows.items():
        defect = matrix.files[file]
        if defect is not None:
            recorded[defect][summary_group(observation)].append(operation)
    versions = json.loads((directory / "environment.json").read_bytes())[
        "tool_versions"
    ]
    repairs_by_defect: dict[str, list[RepairSummary]] = {}
    for pair in load_repairs(directory):
        run = pair.on_file
        if run["equals_base"]:
            repairs_by_defect.setdefault(pair.defect_id, []).append(
                RepairSummary(id=run["repair"], title=run["title"], tool=run["tool"])
            )
    return ReportData(entries, recorded, list(versions.values()), repairs_by_defect)


def check_file(
    path: Path,
    reference: Path | IndexedFasta | None = None,
    *,
    scratch: Path | None = None,
    decompressed: bool = False,
    data: ReportData | None = None,
) -> Report:
    checked = scan(path, reference, scratch=scratch, decompressed=decompressed)
    if data is None:
        data = load_report_data()
    defects: list[DefectReport] = []
    for entry in data.entries:
        finding = checked.findings[entry.id]
        status = (
            "found"
            if finding.count
            else "not_checked"
            if finding.reason
            else "not_found"
        )
        defects.append(
            DefectReport(
                id=entry.id,
                title=entry.title,
                spec_validity=entry.spec_validity,
                status=status,
                reason=finding.reason,
                count=finding.count,
                unit=_UNITS[entry.id],
                evidence=finding.evidence,
                url=f"https://mrimis.github.io/vcf-gauntlet/defects/{entry.id}.html",
                recorded=data.recorded[entry.id],
                fixable=entry.id in FIXABLE_IDS,
                fix=entry.fix,
                repairs=data.repairs.get(entry.id, []),
            )
        )
    found = [d["id"] for d in defects if d["status"] == "found"]
    total = len(defects)
    skipped = sum(d["status"] == "not_checked" for d in defects)
    methods = [
        f"The VCF file was checked with vcf-gauntlet {__version__} ({CITATION_URL}).",
        f"The check found {len(found)} of the {total} catalogued defects: {', '.join(found)}."
        if found
        else "The check found " + none_found_text(total, skipped),
    ]
    return Report(
        tool="vcf-gauntlet",
        version=__version__,
        file=path.name,
        reference=reference.name if reference is not None else None,
        records=checked.records,
        samples=checked.samples,
        unreadable_lines=checked.unreadable_lines,
        found=len(found),
        defects=defects,
        recorded_with=data.versions,
        citation=citation(methods, total, skipped),
    )


def reference_line(report: Report) -> str:
    reference = report["reference"]
    if reference is None:
        skipped = sum(d["status"] == "not_checked" for d in report["defects"])
        reference = f"none given. {skipped} checks need one."
    return f"Reference: {reference}"


def result_text(report: Report) -> str:
    if report["found"]:
        return f"{report['found']} of {len(report['defects'])} known defects found"
    checked = sum(d["status"] != "not_checked" for d in report["defects"])
    return f"none of the {checked} defects that were checked was found"


def repairs_line(repairs: list[RepairSummary]) -> str:
    descriptions = "; ".join(f"{row['title']} ({row['tool']})" for row in repairs)
    return "  Repairs recorded for the test file: " + (descriptions or "none")


def render_report(report: Report) -> str:
    groups = {
        key: [d for d in report["defects"] if d["status"] == key]
        for key in ("found", "not_found", "not_checked")
    }
    lines = [
        f"vcf-gauntlet check, version {report['version']}",
        f"File: {report['file']} ({report['records']} records, {report['samples']} samples)",
        reference_line(report),
    ]
    if n := report["unreadable_lines"]:
        lines.append(f"Unreadable lines: {n}")
    lines.extend(["", f"RESULT: {result_text(report)}.", ""])
    if groups["found"]:
        lines.append("FOUND")
        for d in groups["found"]:
            recorded = d["recorded"]
            commands = sum(map(len, recorded.values()))
            lines.extend(
                [
                    f"{d['id']}  {d['title']}",
                    f"  VCF specification: {d['spec_validity']}",
                    f"  Count: {d['count']} ({d['unit']})",
                    "  Seen in your file:",
                    *("    " + evidence for evidence in d["evidence"]),
                    f"  What {commands} recorded commands did with the test file that has only this defect:",
                ]
            )
            for label, key in zip(GROUP_COUNT_LABELS, GROUP_TITLES, strict=True):
                ops = recorded[key]
                names = f" ({', '.join(ops)})" if ops else ""
                lines.append(f"    {label}: {len(ops)}{names}")
            lines.extend(
                [
                    f"  Fix: {d['fix']}",
                    repairs_line(d["repairs"]),
                    f"  More: {d['url']}",
                    "",
                ]
            )
    for key, heading in (("not_found", "NOT FOUND"), ("not_checked", "NOT CHECKED")):
        if groups[key]:
            lines.append(f"{heading} ({len(groups[key])})")
            for d in groups[key]:
                reason = f": {d['reason']}" if d["reason"] else ""
                lines.append(f"  {d['id']}  {d['title']}{reason}")
    lines.extend(
        [
            "",
            "Recorded with: " + ", ".join(report["recorded_with"]),
            "Cite: " + report["citation"]["cite"],
            "For a methods section: " + report["citation"]["methods"],
            _LIMITS,
        ]
    )
    return "\n".join(lines) + "\n"


def write_json(report: Mapping[str, object], out: Path, inputs: list[Path]) -> None:
    if out.exists() and any(out.samefile(source) for source in inputs):
        raise ValueError("Choose a JSON output file separate from the input files.")
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    temp = NamedTemporaryFile(dir=out.parent, delete=False)
    name = Path(temp.name)
    try:
        with temp:
            temp.write(payload.encode("utf-8"))
        name.replace(out)
    finally:
        name.unlink(missing_ok=True)


def example_report() -> str:
    """Run the checker on the same fixture for both editions of the guide."""
    from .cli import build_corpus

    name = Path("defects/VG015-positions-zero-based.vcf")
    # Documentation in a checkout uses the committed bytes. An installed wheel
    # can reproduce those exact bytes using its canonical generator.
    root = Path(__file__).resolve().parents[2] / "corpus"
    if not Path(__file__).with_name("_results").is_dir():
        return render_report(check_file(root / name, root / "reference.fa"))
    with TemporaryDirectory() as temp:
        root = Path(temp)
        build_corpus(root)
        return render_report(check_file(root / name, root / "reference.fa"))
