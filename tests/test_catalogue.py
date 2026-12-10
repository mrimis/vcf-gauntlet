from pathlib import Path

import pytest

from vcf_gauntlet.catalogue import bundled_catalogue, load_catalogue
from vcf_gauntlet.cli import main

EXAMPLE_NAME = "VG001-example-entry.toml"
EXAMPLE = """\
id = "VG001"
slug = "example-entry"
title = "Catalogue schema example"
category = "header"
summary = "A temporary entry used by the schema tests."
check = "The input has the example condition."
fix = "The fixer changes the example condition."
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


@pytest.mark.parametrize("category", ["header", "structure"])
def test_empty_and_valid_catalogue(tmp_path: Path, category: str) -> None:
    assert load_catalogue(tmp_path) == ()
    example = EXAMPLE.replace('category = "header"', f'category = "{category}"')
    (tmp_path / EXAMPLE_NAME).write_text(example, encoding="utf-8")
    (entry,) = load_catalogue(tmp_path)
    assert entry.id == "VG001"
    assert entry.category == category
    assert entry.needs_reference is True
    assert entry.sources == ("https://example.org/source",)
    assert entry.check == "The input has the example condition."
    assert entry.fix == "The fixer changes the example condition."
    assert entry.spec_note is None


@pytest.mark.parametrize("key", [line.split(" = ")[0] for line in EXAMPLE.splitlines()])
def test_catalogue_requires_every_field(tmp_path: Path, key: str) -> None:
    text = "\n".join(
        line for line in EXAMPLE.splitlines() if not line.startswith(key + " =")
    )
    (tmp_path / EXAMPLE_NAME).write_text(text, encoding="utf-8")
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
        ("category", '"other-category"'),
        ("summary", '"  "'),
        ("check", '" "'),
        ("check", "42"),
        ("fix", '" "'),
        ("fix", "42"),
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
    (tmp_path / EXAMPLE_NAME).write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=rf"VG001-example-entry\.toml: {key}"):
        load_catalogue(tmp_path)


@pytest.mark.parametrize(
    ("old", "new", "duplicate"),
    [("VG001", "VG002", "slug"), ("example-entry", "another-entry", "id")],
)
def test_duplicate_catalogue_fields(
    tmp_path: Path, old: str, new: str, duplicate: str
) -> None:
    (tmp_path / EXAMPLE_NAME).write_text(EXAMPLE, encoding="utf-8")
    (tmp_path / EXAMPLE_NAME.replace(old, new)).write_text(
        EXAMPLE.replace(old, new), encoding="utf-8"
    )
    with pytest.raises(ValueError, match=f"duplicate {duplicate}"):
        load_catalogue(tmp_path)


def test_empty_sources_and_boolean_false(tmp_path: Path) -> None:
    text = EXAMPLE.replace('["https://example.org/source"]', "[]").replace(
        "= true", "= false"
    )
    (tmp_path / EXAMPLE_NAME).write_text(text, encoding="utf-8")
    (entry,) = load_catalogue(tmp_path)
    assert entry.sources == ()
    assert entry.needs_reference is False


def test_spec_note_and_unknown_keys(tmp_path: Path) -> None:
    path = tmp_path / EXAMPLE_NAME
    path.write_text(EXAMPLE + 'spec_note = "A note"\n', encoding="utf-8")
    assert load_catalogue(tmp_path)[0].spec_note == "A note"
    for key in ("spec_note", "misspelled_field"):
        path.write_text(EXAMPLE + f"{key} = 42\n", encoding="utf-8")
        with pytest.raises(ValueError, match=key):
            load_catalogue(tmp_path)


@pytest.mark.parametrize(
    "name", ["example.toml", "VG002-example-entry.toml", "VG001-x.toml"]
)
def test_filename_must_match_entry(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_text(EXAMPLE, encoding="utf-8")
    with pytest.raises(ValueError, match=f"expected filename {EXAMPLE_NAME}"):
        load_catalogue(tmp_path)


def test_published_catalogue_is_current(tmp_path: Path) -> None:
    published = Path(__file__).resolve().parents[1] / "docs" / "CATALOGUE.md"
    rendered = tmp_path / "catalogue.md"
    assert main(["catalogue", "--out", str(rendered)]) == 0
    assert rendered.read_bytes() == published.read_bytes().replace(b"\r\n", b"\n")
    rows = [
        line.split(" | ")
        for line in rendered.read_text(encoding="utf-8").splitlines()[4:]
    ]
    assert rows == [
        [
            f"| {entry.id}",
            entry.title,
            entry.category,
            entry.spec_validity,
            f"{entry.repairable} |",
        ]
        for entry in bundled_catalogue()
    ]
