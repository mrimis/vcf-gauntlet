"""Load the TOML files that define defects in the catalogue."""

import re
import tomllib
from dataclasses import dataclass
from dataclasses import fields as dataclass_fields
from pathlib import Path
from urllib.parse import urlsplit

FIXABLE_IDS = frozenset(
    {
        "VG001",
        "VG002",
        "VG003",
        "VG004",
        "VG008",
        "VG009",
        "VG010",
        "VG012",
        "VG013",
        "VG019",
        "VG020",
    }
)

CATEGORIES = (
    "contig-naming",
    "header",
    "ordering",
    "reference-agreement",
    "representation",
    "genotype",
    "encoding",
    "structure",
    "values",
)


@dataclass(frozen=True)
class Defect:
    id: str
    slug: str
    title: str
    category: str
    summary: str
    check: str
    fix: str
    spec_validity: str
    needs_reference: bool
    repairable: str
    added_in: str
    sources: tuple[str, ...]
    spec_note: str | None = None


def _text(fields: dict[str, object], key: str) -> str:
    value = fields.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a nonempty string")
    return value


def _choice(fields: dict[str, object], key: str, choices: tuple[str, ...]) -> str:
    value = _text(fields, key)
    if value not in choices:
        raise ValueError(f"{key} must be one of {', '.join(choices)}")
    return value


def _defect(fields: dict[str, object]) -> Defect:
    unknown = fields.keys() - {field.name for field in dataclass_fields(Defect)}
    if unknown:
        raise ValueError(f"unknown catalogue keys: {', '.join(sorted(unknown))}")
    spec_note = fields.get("spec_note")
    if spec_note is not None and not isinstance(spec_note, str):
        raise ValueError("spec_note must be text")
    defect_id = _text(fields, "id")
    if (
        not re.fullmatch(r"VG(?:[0-9]{3}|[1-9][0-9]{3,})", defect_id)
        or defect_id == "VG000"
    ):
        raise ValueError("id must be a stable identifier such as VG001")
    slug = _text(fields, "slug")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError(
            "slug must contain lowercase letters, digits or separating hyphens"
        )
    needs_reference = fields.get("needs_reference")
    if not isinstance(needs_reference, bool):
        raise ValueError("needs_reference must be a boolean")
    sources = fields.get("sources")
    if not isinstance(sources, list):
        raise ValueError("sources must be a list of URLs")
    urls: list[str] = []
    for source in sources:
        if not isinstance(source, str) or any(ch.isspace() for ch in source):
            raise ValueError("sources must contain URLs")
        parsed = urlsplit(source)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname:
            raise ValueError("sources must contain HTTP or HTTPS URLs")
        urls.append(source)
    return Defect(
        id=defect_id,
        slug=slug,
        title=_text(fields, "title"),
        category=_choice(fields, "category", CATEGORIES),
        summary=_text(fields, "summary"),
        check=_text(fields, "check"),
        fix=_text(fields, "fix"),
        spec_validity=_choice(fields, "spec_validity", ("valid", "invalid", "unknown")),
        needs_reference=needs_reference,
        repairable=_choice(fields, "repairable", ("yes", "no", "unknown")),
        added_in=_text(fields, "added_in"),
        sources=tuple(urls),
        spec_note=spec_note,
    )


def load_catalogue(directory: Path) -> tuple[Defect, ...]:
    """Read every *.toml entry in filename order, identifying invalid files by path."""
    if not directory.is_dir():
        raise ValueError(f"catalogue directory does not exist: {directory}")
    defects: list[Defect] = []
    ids: set[str] = set()
    slugs: set[str] = set()
    for path in sorted(directory.glob("*.toml")):
        try:
            with path.open("rb") as stream:
                defect = _defect(tomllib.load(stream))
            expected_name = f"{defect.id}-{defect.slug}.toml"
            if path.name != expected_name:
                raise ValueError(f"expected filename {expected_name}")
            if defect.id in ids:
                raise ValueError(f"duplicate id {defect.id}")
            if defect.slug in slugs:
                raise ValueError(f"duplicate slug {defect.slug}")
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        ids.add(defect.id)
        slugs.add(defect.slug)
        defects.append(defect)
    return tuple(defects)


def bundled_catalogue() -> tuple[Defect, ...]:
    """Load the wheel's catalogue, or the source catalogue in an editable checkout."""
    module = Path(__file__).resolve()
    directory = module.with_name("_catalogue")
    if not directory.is_dir():
        directory = module.parents[2] / "catalogue" / "defects"
    return load_catalogue(directory)


def render_catalogue(entries: tuple[Defect, ...]) -> str:
    """Render one Markdown row per defect in permanent ID order."""
    lines = [
        "# Defect catalogue",
        "",
        "| ID | Title | Category | spec_validity | repairable |",
        "| --- | --- | --- | --- | --- |",
    ]
    for entry in sorted(entries, key=lambda item: int(item.id[2:])):
        title = " ".join(entry.title.splitlines()).replace("|", r"\|")
        lines.append(
            f"| {entry.id} | {title} | {entry.category} "
            f"| {entry.spec_validity} | {entry.repairable} |"
        )
    return "\n".join(lines) + "\n"
