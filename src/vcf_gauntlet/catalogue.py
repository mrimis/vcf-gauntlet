"""Load the TOML files that define defects in the catalogue."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Defect:
    id: str
    slug: str
    title: str
    category: str
    summary: str
    spec_validity: str
    needs_reference: bool
    repairable: str
    added_in: str
    sources: tuple[str, ...]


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
        category=_text(fields, "category"),
        summary=_text(fields, "summary"),
        spec_validity=_choice(fields, "spec_validity", ("valid", "invalid", "unknown")),
        needs_reference=needs_reference,
        repairable=_choice(fields, "repairable", ("yes", "no", "unknown")),
        added_in=_text(fields, "added_in"),
        sources=tuple(urls),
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
