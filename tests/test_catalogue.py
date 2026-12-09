from pathlib import Path

import pytest

from vcf_gauntlet.catalogue import load_catalogue

EXAMPLE = """\
id = "VG001"
slug = "example-entry"
title = "Catalogue schema example"
category = "example"
summary = "A temporary entry used by the schema tests."
spec_validity = "unknown"
needs_reference = true
repairable = "yes"
added_in = "0.1"
sources = ["https://example.org/source"]
"""


def test_repository_catalogue() -> None:
    directory = Path(__file__).resolve().parents[1] / "catalogue" / "defects"
    entries = load_catalogue(directory)
    assert len(entries) == len(list(directory.glob("*.toml")))


def test_empty_and_valid_catalogue(tmp_path: Path) -> None:
    assert load_catalogue(tmp_path) == ()
    (tmp_path / "example.toml").write_text(EXAMPLE, encoding="utf-8")
    (entry,) = load_catalogue(tmp_path)
    assert entry.id == "VG001"
    assert entry.needs_reference is True
    assert entry.sources == ("https://example.org/source",)


@pytest.mark.parametrize("key", [line.split(" = ")[0] for line in EXAMPLE.splitlines()])
def test_catalogue_requires_every_field(tmp_path: Path, key: str) -> None:
    text = "\n".join(
        line for line in EXAMPLE.splitlines() if not line.startswith(key + " =")
    )
    (tmp_path / "example.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=key):
        load_catalogue(tmp_path)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("id", '"VG01"'),
        ("id", '"VG000"'),
        ("slug", '"Bad Slug"'),
        ("title", '""'),
        ("category", "42"),
        ("summary", '"  "'),
        ("spec_validity", '"probably"'),
        ("needs_reference", '"true"'),
        ("repairable", "true"),
        ("added_in", "1"),
        ("sources", '"https://example.org"'),
        ("sources", '["example.org"]'),
        ("sources", '["https://"]'),
        ("sources", "[5]"),
    ],
)
def test_catalogue_rejects_invalid_fields(tmp_path: Path, key: str, value: str) -> None:
    text = "\n".join(
        f"{key} = {value}" if line.startswith(key + " =") else line
        for line in EXAMPLE.splitlines()
    )
    (tmp_path / "example.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=rf"example\.toml: {key}"):
        load_catalogue(tmp_path)


@pytest.mark.parametrize(
    ("old", "new", "duplicate"),
    [("VG001", "VG002", "slug"), ("example-entry", "another-entry", "id")],
)
def test_duplicate_catalogue_fields(
    tmp_path: Path, old: str, new: str, duplicate: str
) -> None:
    (tmp_path / "one.toml").write_text(EXAMPLE, encoding="utf-8")
    (tmp_path / "two.toml").write_text(EXAMPLE.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match=f"duplicate {duplicate}"):
        load_catalogue(tmp_path)


def test_empty_sources_and_boolean_false(tmp_path: Path) -> None:
    text = EXAMPLE.replace('["https://example.org/source"]', "[]").replace(
        "= true", "= false"
    )
    (tmp_path / "example.toml").write_text(text, encoding="utf-8")
    (entry,) = load_catalogue(tmp_path)
    assert entry.sources == ()
    assert entry.needs_reference is False
