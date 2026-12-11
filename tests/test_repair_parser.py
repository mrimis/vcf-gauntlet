import json
import tomllib
from pathlib import Path

import pytest

from vcf_gauntlet.operations import parse_repairs

ROOT = Path(__file__).resolve().parents[1]


def definition(**changes):
    values = {
        "id": "one",
        "tool": "reader",
        "title": "One recorded repair",
        "defects": ["VG001"],
        "version_command": ["reader", "--version"],
        "output": "stdout",
        **changes,
    }
    return (
        "[[repair]]\n"
        + "".join(f"{key} = {json.dumps(value)}\n" for key, value in values.items())
        + 'steps = [{args = ["reader", "{input}"]}]\n'
    ).encode()


def test_committed_repairs_preserve_definition_order():
    data = (ROOT / "tools/repairs.toml").read_bytes()
    tables = tomllib.loads(data.decode())["repair"]
    repairs = parse_repairs(data)
    assert len(repairs) == 20
    assert [r.id for r in repairs] == [t["id"] for t in tables]
    for repair, table in zip(repairs, tables, strict=True):
        assert repair.title == table["title"]
        assert repair.defects == tuple(table["defects"])
        assert [s.template() for s in repair.operation.steps] == table["steps"]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (definition(unknown="x"), "unknown"),
        (definition() + definition(), "duplicate repair id"),
        (definition(defects=[]), "nonempty list"),
        (definition(defects=["VG099"]), "unknown defect"),
        (definition(defects=["VG011"]), "not repairable"),
        (definition(title="one\ntwo"), "one line"),
        (definition().replace(b'title = "One recorded repair"\n', b""), "title"),
    ],
)
def test_invalid_repair_definitions(data, message):
    with pytest.raises(ValueError, match=message):
        parse_repairs(data)
