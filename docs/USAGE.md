# Use the corpus

## Get the corpus

To build the corpus in your own project, use Python 3.11 or newer. This pip install needs Git on the machine.

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.1.0"
vcf-gauntlet build --out corpus
vcf-gauntlet verify corpus
```

To get a checkout with the generated files already in its corpus folder, clone the release tag.

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/mrimis/vcf-gauntlet.git
cd vcf-gauntlet
python -m pip install -e .
```

[Download the clean VCF](https://mrimis.github.io/vcf-gauntlet/corpus/base.vcf), or [choose a defect](https://mrimis.github.io/vcf-gauntlet/index.html#summary) and use the download link on its page. For the whole checkout, follow the concept DOI to the [release archive on Zenodo](https://doi.org/10.5281/zenodo.25027971) and select version v0.1.0.

## Check what you got

The `verify` command builds a temporary copy and compares it with your corpus.

```sh
vcf-gauntlet verify corpus
```

To check a download without Python, compare its SHA-256 digest with `sha256` for the same path in [manifest.json](https://mrimis.github.io/vcf-gauntlet/corpus/manifest.json). For example, on a system with `sha256sum`, check the clean base with this command.

```sh
sha256sum corpus/base.vcf
```

## Test your tool with pytest

Save the module as `test_with_vcf_gauntlet.py` in your project. Set `COMMAND` to run your tool. The test passes the VCF path as its last argument. An exit code of zero means `accept`, and a nonzero exit code means `reject`. Set `DECISIONS` to the outcome you expect for each defect ID.

```python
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
```

For a first run, save this stand-in as `toy_tool.py` beside the test module.

```python
"""A stand-in for a reader that accepts or rejects a corpus VCF."""

import re
import sys
from pathlib import Path


def rejection(data: bytes) -> str | None:
    if b"\r" in data:
        return "Carriage return in the file"
    if not data.endswith(b"\n"):
        return "Missing final line feed"

    lines = data.split(b"\n")
    declared = set()
    for line in lines:
        if line.startswith(b"##contig=<"):
            fields = line.removeprefix(b"##contig=<").removesuffix(b">")
            # Quoted metadata values may contain commas.
            for field in re.findall(rb'(?:[^,"]|"(?:[^"\\]|\\.)*")+', fields):
                if field.startswith(b"ID="):
                    declared.add(field[3:])
    records = [
        line.split(b"\t", 2) for line in lines if line and not line.startswith(b"#")
    ]
    if any(row[0] not in declared for row in records):
        return "Record CHROM has no contig declaration"

    seen = set()
    previous_chrom = None
    for row in records:
        chrom = row[0]
        if chrom != previous_chrom:
            if chrom in seen:
                return "Contig records form more than one block"
            seen.add(chrom)
            previous_chrom = chrom

    for left, right in zip(records, records[1:]):
        if left[0] == right[0] and int(right[1]) < int(left[1]):
            return "POS decreases within a contig"
    return None


if __name__ == "__main__":
    reason = rejection(Path(sys.argv[1]).read_bytes())
    if reason is not None:
        sys.exit(reason)
```

Run pytest from the folder containing both files. The test reads `corpus/` in that directory by default. Set `VCF_GAUNTLET_CORPUS` to use another location.

```sh
python -m pip install pytest
python -m pytest -v test_with_vcf_gauntlet.py
```

## Test your tool from a shell

Save the script as `run_all.sh`. It prints one tab-separated line per VCF with the exit status and input path.

```sh
#!/bin/sh
if [ "$#" -lt 2 ]; then
    printf 'Usage: sh run_all.sh CORPUS_DIR COMMAND [ARG ...]\n' >&2
    exit 2
fi
corpus=$1
shift
if [ ! -f "$corpus/base.vcf" ]; then
    printf 'Missing clean base: %s/base.vcf\n' "$corpus" >&2
    exit 2
fi
for file in "$corpus/base.vcf" "$corpus"/defects/*.vcf; do
    [ -f "$file" ] || continue
    if "$@" "$file" >/dev/null 2>&1; then
        status=0
    else
        status=$?
    fi
    printf '%s\t%s\n' "$status" "$file"
done
```

Run it with the stand-in below, then replace the command and its arguments with your own. The script supplies the input path as the last argument.

```sh
sh run_all.sh corpus python toy_tool.py
```

## Run it in GitHub Actions

Save this workflow as `.github/workflows/vcf-gauntlet.yml` in your repository. Commit your test module at the repository root along with the program named in `COMMAND`. To try the example unchanged, commit the stand-in script beside it.

```yaml
name: Test VCF compatibility

on: [push, pull_request]

permissions:
  contents: read

jobs:
  corpus:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - run: python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.1.0" pytest
      - run: vcf-gauntlet build --out vcf-gauntlet-corpus
      - run: vcf-gauntlet verify vcf-gauntlet-corpus
      - run: python -m pytest -q test_with_vcf_gauntlet.py
        env:
          VCF_GAUNTLET_CORPUS: vcf-gauntlet-corpus
```

## Read the published observations

Use the [message index](https://mrimis.github.io/vcf-gauntlet/messages.html) to find every observation that printed a particular line.

The catalogue lists defect definitions and the path for each VCF. [https://mrimis.github.io/vcf-gauntlet/data/catalogue.json](https://mrimis.github.io/vcf-gauntlet/data/catalogue.json)

Each line records one operation on one corpus file. [https://mrimis.github.io/vcf-gauntlet/data/observations.jsonl](https://mrimis.github.io/vcf-gauntlet/data/observations.jsonl)

The environment records the harness version, operations file digest and tool version lines. [https://mrimis.github.io/vcf-gauntlet/data/environment.json](https://mrimis.github.io/vcf-gauntlet/data/environment.json)

Use a defect ID to connect a catalogue entry to its manifest item and observations. The clean base has a null defect ID in both the manifest and observations.

### Manifest fields

| Field | Meaning |
| --- | --- |
| `generator_version` | Version of the generator that built the corpus. |
| `seed` | Seed used to generate this copy. |
| `files` | List of generated payloads, one entry per file. |
| `files[].path` | Path to the payload relative to the corpus folder. |
| `files[].sha256` | SHA-256 digest of the complete file bytes. |
| `files[].size` | Size of the file in bytes. |
| `files[].defect_id` | Catalogue ID for a defect file, or null for a base or support file. |

### Catalogue fields

| Field | Meaning |
| --- | --- |
| `id` | Permanent identifier for the condition. |
| `slug` | Short name used with the ID in the filename. |
| `title` | Name of the defect as shown in the catalogue. |
| `category` | Group of compatibility conditions to which the defect belongs. |
| `summary` | Rule used to change the clean base. |
| `spec_validity` | Whether the VCF on its own is valid, invalid or of unknown validity under VCF 4.2. |
| `needs_reference` | Whether evaluating the condition requires the paired reference. |
| `repairable` | Whether the clean base can be recovered exactly from the defect file and reference, recorded as yes, no or unknown. |
| `added_in` | Release series in which the entry was added. |
| `sources` | URLs supporting the entry’s statements about the specification. |
| `spec_note` | Optional explanation of the validity assessment. |
| `path` | Path to the defect VCF relative to the corpus folder. |

### Observation fields

| Field | Meaning |
| --- | --- |
| `operation` | ID of the operation that ran. |
| `tool` | Name of the tool configured for the operation. |
| `tool_version` | Version line selected from the version command’s combined stdout and stderr. |
| `file` | Path of the input VCF relative to the corpus folder. |
| `defect_id` | Catalogue ID for the input, or null for the clean base. |
| `input_sha256` | SHA-256 digest of the input VCF bytes. |
| `steps` | Configured command steps in execution order, with placeholders as written. |
| `steps[].args` | List of arguments for one command, starting with the executable. |
| `steps[].stdout` | Optional destination for that step’s standard output. |
| `status` | How the operation ended, recorded as exit0, nonzero, signal or timeout. |
| `exit_code` | Exit code of the last step run, a negative signal number for a signal, or null for a timeout. |
| `failed_step` | Number of the first unsuccessful step, counting from one, or null when all steps succeeded. |
| `output` | Comparison of a produced VCF with the input, clean base or clean run, or none for an operation without a VCF result. |
| `output_detail` | Details of the VCF comparison, or null when no comparison applies. |
| `output_detail.record_count` | Number of records in the output VCF. |
| `output_detail.records_vs_input` | Comparison of the ordered output records with the input records. |
| `output_detail.records_vs_base` | Comparison of the ordered output records with the clean base records. |
| `output_detail.records_vs_clean_run` | Comparison with records from this operation on the clean base, or null if unavailable. |
| `output_detail.contigs_vs_input` | Whether the ordered contig IDs and lengths match the input. |
| `output_detail.contigs_vs_base` | Whether the ordered contig IDs and lengths match the clean base. |
| `output_detail.contigs_vs_clean_run` | Whether the ordered contig IDs and lengths match the clean run, or null if unavailable. |
| `output_detail.comparison_sha256` | SHA-256 digest of the output’s ordered contig IDs, lengths and raw record lines. |
| `warned` | Whether any retained stderr or report line matched the operation’s warning pattern. |
| `stderr_tail` | Last three retained stderr lines, or fewer if fewer were retained. |
| `report_head` | First three retained report lines, or fewer if fewer were retained. |

The record comparison values are `identical`, `equivalent`, `core` and `different`. If a successful step produced no file at the expected output path, `missing_output` is true in `output_detail` and the output class is `differs`.

## Pin a release and cite it

Pin v0.1.0 in your tests to keep using these files. File contents can change between releases. A defect ID keeps its meaning for good.

Mrinal Mishra. *vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour*. Dataset, version 0.1.0. Zenodo. https://doi.org/10.5281/zenodo.25027972. Each release has its own DOI, and https://doi.org/10.5281/zenodo.25027971 always resolves to the latest release. [Repository](https://github.com/mrimis/vcf-gauntlet) · [Citation metadata](https://github.com/mrimis/vcf-gauntlet/blob/main/CITATION.cff)
