# Change COMMAND to run your tool, with the VCF path as its final argument.
# Change DECISIONS to the behaviour you expect from your tool for each defect.
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

COMMAND = [sys.executable, str(Path(__file__).with_name("toy_tool.py"))]
DECISIONS = {
    "VG001": "accept",
    "VG002": "reject",
    "VG003": "accept",
    "VG004": "reject",
    "VG005": "accept",
    "VG006": "accept",
    "VG007": "accept",
    "VG008": "reject",
    "VG009": "reject",
    "VG010": "accept",
    "VG011": "accept",
    "VG012": "reject",
    "VG013": "accept",
    "VG014": "accept",
    "VG015": "accept",
    "VG016": "accept",
    "VG017": "accept",
    "VG018": "accept",
    "VG019": "accept",
    "VG020": "reject",
    "VG021": "accept",
    "VG022": "accept",
    "VG023": "accept",
}
CORPUS = Path(os.environ.get("VCF_GAUNTLET_CORPUS", "corpus"))
FILES = json.loads((CORPUS / "manifest.json").read_bytes())["files"]
DEFECTS = [entry for entry in FILES if entry["defect_id"] is not None]


def check(path, expected):
    run = subprocess.run([*COMMAND, str(CORPUS / path)], capture_output=True)
    actual = "accept" if run.returncode == 0 else "reject"
    assert actual == expected, f"{path}: exit {run.returncode}, stderr {run.stderr!r}"


def test_clean_base():
    (base,) = [
        f for f in FILES if f["defect_id"] is None and f["path"].endswith(".vcf")
    ]
    check(base["path"], "accept")


@pytest.mark.parametrize("entry", DEFECTS, ids=lambda entry: entry["defect_id"])
def test_defect(entry):
    defect_id = entry["defect_id"]
    assert defect_id in DECISIONS, f"Missing decision for {defect_id}"
    check(entry["path"], DECISIONS[defect_id])
