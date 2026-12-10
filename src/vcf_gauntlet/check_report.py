"""Join findings about one input with the published observations of the corpus."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import TypedDict

from . import __version__
from .catalogue import bundled_catalogue
from .checker import scan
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
}
_LIMITS = (
    "Limits: the check looks for the defects of the catalogue and for nothing else. "
    "A file without a finding can still have other problems. The tool results describe "
    "the test files of the corpus, each with one defect. Your file may behave differently."
)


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


def check_file(path: Path, reference: Path | None = None) -> Report:
    checked = scan(path, reference)
    module = Path(__file__).resolve()
    directory = module.with_name("_results")
    if not directory.is_dir():
        directory = module.parents[2] / "results"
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
    defects: list[DefectReport] = []
    for entry in entries:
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
                recorded=recorded[entry.id],
            )
        )
    return Report(
        tool="vcf-gauntlet",
        version=__version__,
        file=path.name,
        reference=reference.name if reference is not None else None,
        records=checked.records,
        samples=checked.samples,
        unreadable_lines=checked.unreadable_lines,
        found=sum(d["status"] == "found" for d in defects),
        defects=defects,
        recorded_with=list(versions.values()),
    )


def render_report(report: Report) -> str:
    groups = {
        key: [d for d in report["defects"] if d["status"] == key]
        for key in ("found", "not_found", "not_checked")
    }
    ref = report["reference"]
    if ref is None:
        ref = f"none given. {len(groups['not_checked'])} checks need one."
    lines = [
        f"vcf-gauntlet check, version {report['version']}",
        f"File: {report['file']} ({report['records']} records, {report['samples']} samples)",
        f"Reference: {ref}",
    ]
    if n := report["unreadable_lines"]:
        lines.append(f"Unreadable lines: {n}")
    lines.append("")
    if groups["found"]:
        lines.extend(
            [
                f"RESULT: {report['found']} of {len(report['defects'])} known defects found.",
                "",
                "FOUND",
            ]
        )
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
            lines.extend([f"  More: {d['url']}", ""])
    else:
        lines.extend(
            [
                f"RESULT: none of the {len(groups['not_found'])} defects that were checked was found.",
                "",
            ]
        )
    for key, heading in (("not_found", "NOT FOUND"), ("not_checked", "NOT CHECKED")):
        if groups[key]:
            lines.append(f"{heading} ({len(groups[key])})")
            for d in groups[key]:
                reason = f": {d['reason']}" if d["reason"] else ""
                lines.append(f"  {d['id']}  {d['title']}{reason}")
    lines.extend(["", "Recorded with: " + ", ".join(report["recorded_with"]), _LIMITS])
    return "\n".join(lines) + "\n"


def write_json(report: Report, out: Path, inputs: list[Path]) -> None:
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
