# Use the corpus

## Check your own VCF

You can run the check in your browser, with nothing to install. [Check your VCF in the browser](https://mrimis.github.io/vcf-gauntlet/check.html)

The checker reads one VCF file and looks for the defects of the catalogue. For each defect that it finds, it shows what it saw in your file and what the recorded commands did with the test file that has the same defect.

The install line names the latest release. It needs Python 3.11 or newer and Git.

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.2.0"
vcf-gauntlet check my.vcf.gz
vcf-gauntlet check my.vcf.gz --reference genome.fa
```

The file can be plain text or compressed with gzip or bgzip. The command reads it on your computer and sends nothing anywhere.

Some checks compare the file with a reference genome. Give the FASTA that the file was made with. Its index, the .fai file, must stand beside it. Without a reference those checks are listed as not checked.

Here is the report for the test file VG015 with the reference of the corpus.

```text
vcf-gauntlet check, version 0.3.0.dev0
File: VG015-positions-zero-based.vcf (60 records, 3 samples)
Reference: reference.fa

RESULT: 1 of 23 known defects found.

FOUND
VG015  Positions one too small on one contig
  VCF specification: valid
  Count: 1 (contigs)
  Seen in your file:
    chr3: 7 of 11 records differ from the reference at POS, and 11 of 11 match at POS plus one.
  What 17 recorded commands did with the test file that has only this defect:
    Stopped with an error: 3 (bcftools-norm, ebi-assembly-checker, gatk-validate)
    Finished, same as the file it was given: 9 (bcftools-norm-join, bcftools-sort, bcftools-view, cyvcf2-roundtrip, gatk-select, gatk-sortvcf, pysam-roundtrip, vcfr-roundtrip, vcftools-recode)
    Finished, same as the clean file: 0
    Finished, other output: 1 (plink2-export)
    Finished, no VCF written: 4 (ebi-vcf-validator, gatk-index, htslib-bgzip-tabix, scikit-allel-read)
  Fix: The fixer leaves this defect alone. A repair would change positions.
  Repairs recorded for the test file: Add one to POS on chr3 (awk)
  More: https://mrimis.github.io/vcf-gauntlet/defects/VG015.html

NOT FOUND (22)
  VG001  Contig names without the chr prefix
  VG002  No ##contig lines in the header
  VG003  Mitochondrial contig first
  VG004  Two neighbouring records out of order
  VG005  REF and ALT exchanged at one site
  VG006  REF matches neither the reference nor ALT
  VG007  Repeat indels at their rightmost position
  VG008  Windows line endings
  VG009  CHROM values without the chr prefix, header unchanged
  VG010  Contig lengths that disagree with the reference
  VG011  INFO key used but not declared
  VG012  One contig split into two blocks
  VG013  One record written twice
  VG014  REF and ALT on the opposite strand at one site
  VG016  Multi-allelic sites split, other alleles written as reference
  VG017  Multi-allelic sites split, other alleles written as missing
  VG018  Insertion with a redundant trailing base
  VG019  Lower-case bases at one site
  VG020  No line feed after the last record
  VG021  Genotypes written as dates
  VG022  Genotype with an allele number that the record does not have
  VG023  INFO field with another number of values than declared

Recorded with: bcftools 1.25, cyvcf2 0.35.0, The Genome Analysis Toolkit (GATK) v4.6.2.0, tabix (htslib) 1.25, PLINK v2.0.0-b.1.4 64-bit (7 Nov 2026), pysam 0.24.1, scikit-allel 1.3.13, vcfR 1.16.0 (R version 4.5.3 (2026-03-11)), vcf-assembly-checker version 0.10.2, vcf_validator version 0.10.2, VCFtools (0.1.17)
Cite: Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version 0.3.0.dev0. Zenodo. https://doi.org/10.5281/zenodo.25027971
For a methods section: The VCF file was checked with vcf-gauntlet 0.3.0.dev0 (https://doi.org/10.5281/zenodo.25027971). The check found 1 of the 23 catalogued defects: VG015.
Limits: the check looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems. The tool results describe the test files of the corpus, each with one defect. Your file may behave differently.
```

A report has three lists. Found: the defect is in the file. Not found: the check ran and saw nothing. Not checked: the check could not run, and the report says why.

The command ends with status 0 when it finds nothing, with 1 when it finds a defect and with 2 when it cannot check the file. Add --json report.json to get the same content in a form for programs.

The check covers the defects of the catalogue and nothing else. A file without a finding can still have other problems. The tool results in a report belong to the test files of the corpus. They are not a forecast for your file. The checker looks at the format of a file. It does not judge variants or samples.

## Check many files

<a id="check-many"></a>

The command check-many checks every VCF file that you name and writes one table. A row is a file, and every defect of the catalogue has a column.

The command check-many is newer than release 0.2.0. Until the next release, install the development version to use it:

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@main"
```

```sh
vcf-gauntlet check-many calls/*.vcf.gz --reference genome.fa --out gauntlet
vcf-gauntlet check-many --list files.txt --out gauntlet
```

The files can be named on the command line or in a text file with one path in each line. With --list - the command reads the paths from the standard input. A file that is named twice is checked once. The option --reference works as in check and holds for all files.

The command writes a new folder, here gauntlet. The folder must not exist yet. It holds four things. summary.tsv is the table. summary.json holds the same for programs. The folder reports holds the report of check for each file, as text. vcf-gauntlet_mqc.json is a table for MultiQC.

Here is the report for the clean file and three test files of the corpus.

```text
vcf-gauntlet check-many, version 0.3.0.dev0
Files: 4
Reference: reference.fa

RESULT: known defects found in 3 of 4 files.

DEFECTS FOUND (3)
  VG001  Contig names without the chr prefix: 1 file
  VG004  Two neighbouring records out of order: 1 file
  VG015  Positions one too small on one contig: 1 file

FILES WITH A DEFECT (3)
  VG001-contig-names-unprefixed.vcf: VG001
  VG004-positions-unsorted.vcf: VG004
  VG015-positions-zero-based.vcf: VG015

Written to gauntlet: summary.tsv, summary.json, vcf-gauntlet_mqc.json and 4 reports in the folder reports
Cite: Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version 0.3.0.dev0. Zenodo. https://doi.org/10.5281/zenodo.25027971
For a methods section: 4 VCF files were checked with vcf-gauntlet 0.3.0.dev0 (https://doi.org/10.5281/zenodo.25027971). 3 files had at least one of its 23 catalogued defects.
Limits: the check looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems.
```

A row carries the name of its file. When two files have the same name, the names of their folders are put in front, as many as it takes to tell the files apart. A file that cannot be read gets a row with the reason, and the other files are still checked.

The command ends with status 0 when no file has a defect, with 1 when at least one file has one and with 2 when at least one file could not be read.

MultiQC reads vcf-gauntlet_mqc.json when it searches the folder. Its report then has a section vcf-gauntlet with one row for each file. MultiQC shortens file names in its own way, for example base.vcf to base. Two files with the same short name share one row there. Its option --fullnames keeps the full names.

A pipeline often checks one file in each step. For that, the option --multiqc of check writes the same kind of table for one file. The name of the table file must end with _mqc.json. MultiQC joins the tables of all steps into one.

```sh
vcf-gauntlet check sample1.vcf.gz --multiqc sample1.vcf-gauntlet_mqc.json
multiqc .
```

The hosted workflow of this project reads both kinds of table with MultiQC 1.35 and compares every cell. The table file has the format that MultiQC calls [custom content](https://docs.seqera.io/multiqc/custom_content/).

## Fix what can be fixed

The fixer writes a repaired copy of your VCF. Your own file stays as it is.

It repairs only what it can repair without changing a position, an allele or a genotype: line ends, the case of bases, contig names, ##contig lines, the order of records, and exact copies of a record line. It leaves every other defect alone and says so in its report.

```sh
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz --reference genome.fa
```

The output is plain text, or [BGZF](https://www.htslib.org/doc/bgzip.html) when its name ends in .gz or .bgz. BGZF is the kind of gzip file that bgzip writes and that tabix can index. The fixer does not overwrite a file. While it works, the fixer needs free space in the folder of the output, about three times the size of the unpacked VCF. If the fixer is killed, a hidden folder whose name starts with .vcf-gauntlet- can stay in that folder, and you can delete it.

Four fixes need the reference genome that the file was made with: contig names, missing ##contig lines, contig lengths and contig order. The fixer takes contig lengths from a reference only when the records of the file agree with it.

Here is the report for the test file VG009 with the reference of the corpus.

```text
vcf-gauntlet fix, version 0.3.0.dev0
File: VG009-chrom-unprefixed-in-records.vcf (60 records, 3 samples)
Reference: reference.fa
Output: fixed.vcf.gz (BGZF, 60 records)

BEFORE: 1 of 23 known defects found.
AFTER: none of the 23 defects that were checked was found in the output.

FIXED
VG009  CHROM values without the chr prefix, header unchanged
  Found: 60 (records)
  Done: 60 records got the contig name that the ##contig lines use.

Verified: the fixer read its output back. Apart from the fixes listed above, every record line is the same as in the input.
Cite: Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version 0.3.0.dev0. Zenodo. https://doi.org/10.5281/zenodo.25027971
For a methods section: The VCF file was passed through the fixer of vcf-gauntlet 0.3.0.dev0 (https://doi.org/10.5281/zenodo.25027971). The fixer repaired 1 of the 23 catalogued defects: VG009. The check of the output file found none of the 23 catalogued defects.
Limits: the fixer repairs only what it can repair without changing a position, an allele or a genotype. The check after the fix looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems.
```

A report has up to three lists. Fixed: the defect was found and is not in the output. Not fixed: the defect is in the output, and the report says why. Not checked: the check could not run.

The fixer checks its own work. After a fix it reads its output back and compares it with the input, record by record. If the two differ in more than the fixes, it writes nothing.

The command ends with status 0 when the output has no finding, with 1 when a defect is left and with 2 when it wrote nothing. It writes nothing when the output file exists already. It also writes nothing when a fix is due and the file has a line that is neither a header line nor a record.

For 10 of the 12 defects that the fixer leaves, the list of repairs holds a command of another tool that was run on the test file and gave back the clean file. [Repairs with other tools](REPAIRS.md)

What the fixer does for each defect:

- VG001 Contig names without the chr prefix: With a reference. The fixer gives every contig the name that the reference uses, in the ##contig lines and in the CHROM column. It changes no name when the file has breakend alleles, or when a name and its twin both occur in the file.
- VG002 No ##contig lines in the header: With a reference. The fixer writes one ##contig line for every contig of the reference, with its length. It does so only when the records of the file agree with the reference.
- VG003 Mitochondrial contig first: With a reference. The fixer puts the ##contig lines and the records into the contig order of the reference.
- VG004 Two neighbouring records out of order: The fixer sorts the records of each contig by POS. Records with the same POS keep their order.
- VG005 REF and ALT exchanged at one site: The fixer leaves this defect alone. A repair would exchange alleles and change genotypes.
- VG006 REF matches neither the reference nor ALT: The fixer leaves this defect alone. It cannot know the right allele.
- VG007 Repeat indels at their rightmost position: The fixer leaves this defect alone. A repair would change positions and alleles.
- VG008 Windows line endings: The fixer ends every line with a line feed alone.
- VG009 CHROM values without the chr prefix, header unchanged: The fixer gives every record the contig name that the ##contig lines use. It changes no name when the file has breakend alleles.
- VG010 Contig lengths that disagree with the reference: With a reference. The fixer writes the length from the reference into each ##contig line. It does so only when the records of the file agree with the reference.
- VG011 INFO key used but not declared: The fixer leaves this defect alone. It cannot know the type and number of an undeclared key.
- VG012 One contig split into two blocks: The fixer puts all records of a contig into one block and sorts them by POS. The blocks follow the order in which the contigs first appear.
- VG013 One record written twice: The fixer drops a record line that is an exact copy of an earlier line at the same site. Copies that differ in any column stay.
- VG014 REF and ALT on the opposite strand at one site: The fixer leaves this defect alone. A repair would change alleles.
- VG015 Positions one too small on one contig: The fixer leaves this defect alone. A repair would change positions.
- VG016 Multi-allelic sites split, other alleles written as reference: The fixer leaves this defect alone. A repair would join records and change genotypes.
- VG017 Multi-allelic sites split, other alleles written as missing: The fixer leaves this defect alone. A repair would join records and change genotypes.
- VG018 Insertion with a redundant trailing base: The fixer leaves this defect alone. A repair would change alleles.
- VG019 Lower-case bases at one site: The fixer writes the bases of REF and ALT in upper case.
- VG020 No line feed after the last record: The fixer adds a line feed after the last line.
- VG021 Genotypes written as dates: The fixer leaves this defect alone. A date does not say for certain which genotype it replaced.
- VG022 Genotype with an allele number that the record does not have: The fixer leaves this defect alone. The file does not say which allele was meant.
- VG023 INFO field with another number of values than declared: The fixer leaves this defect alone. The file does not say which values are right.

## Look up an error message

<a id="explain"></a>

A tool has stopped on your VCF, and its message says little about the file. The record of this project holds the lines that the tools printed for the test files. The command explain looks your message up in those lines and names the test files that gave the same message.

The command explain is newer than release 0.2.0. Until the next release, install the development version to use it:

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@main"
```

```sh
vcf-gauntlet explain --file error.log
vcf-gauntlet explain "Reference allele mismatch at chr17:43044295 .. REF_SEQ:'G' vs VCF:'A'"
vcf-gauntlet explain --file error.log --json explain.json
```

A message often holds quotes and brackets, and a shell reads those in its own way. So the safe way is a file with the lines that the tool printed. With --file - the command reads the standard input. It reads at most the last 10,000 lines.

The command compares lines by their words. It leaves out what changes from file to file: file names, quoted names, contig names, positions, bases and numbers. It reports the strongest of three kinds of match. The same message: the words are the same, and the names and numbers stand in the same places. A longer or shorter form: one line holds all words of the other in one unbroken run of at least four words. A similar message: the two lists of words reach a score of 0.7 or more, on a scale where 1 means the same words in the same order.

Here is the report for the second command above.

```text
vcf-gauntlet explain, version 0.3.0.dev0

RESULT: the record has a match for this line.

MESSAGE
  Reference allele mismatch at chr17:43044295 .. REF_SEQ:'G' vs VCF:'A'
  The record holds this message, apart from names and numbers.
  Recorded line: Reference allele mismatch at chr2:122 .. REF_SEQ:'C' vs VCF:'G'
  Printed by: bcftools 1.25 (bcftools-norm)
  Test files with this message:
    VG005 REF and ALT exchanged at one site
    VG006 REF matches neither the reference nor ALT
    VG014 REF and ALT on the opposite strand at one site
    VG015 Positions one too small on one contig
  More: https://mrimis.github.io/vcf-gauntlet/messages.html#message-b666cf4a316436172061a9251d2d903d4541eb75ba9dcd688bede5d9ac0d4f6e

Next step: vcf-gauntlet check YOUR.vcf looks for these defects in your own file.
Cite: Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version 0.3.0.dev0. Zenodo. https://doi.org/10.5281/zenodo.25027971
Limits: the record keeps the last three stderr lines and the first three report lines of each run, on small test files with one defect each. The same message, and still more a similar one, can have another cause in your file. Most messages of a tool are not in the record.
```

A match names the recorded line, the tools that printed it and the test files that gave it. Each test file has one defect, so the list names the defects that are worth a look. The command check looks for them in your file. A line that a tool printed for the clean file as well does not point to a defect, and the report says so.

The command ends with status 0 when the record has a match for at least one line, with 1 when it has none and with 2 when it was given no line with a word. The record keeps only the last three stderr lines and the first three report lines of each run. Most messages of a tool are not in it. The same message can have another cause in your file.

## Run the recorded commands with your own tools

<a id="rerun"></a>

The results of this project were recorded with one version of each tool. Your versions may behave differently. The command rerun runs the recorded commands again with the tools on your computer and compares every run with the record.

The command rerun is newer than release 0.2.0. Until the next release, install the development version to use it:

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@main"
```

```sh
vcf-gauntlet rerun
vcf-gauntlet rerun --tool bcftools --tool htslib
vcf-gauntlet rerun --json rerun.json
```

The command builds the test files itself, so it needs no download. It takes every tool from your PATH. The option --tool limits the run to the tools that you name, by their names in the results tables. A tool that is not found is listed under NOT RUN with the reason. pysam, cyvcf2 and scikit-allel run with the program named python, and vcfR runs with Rscript.

For each run the command compares four facts with the record: the status, the exit code, the step that failed and the output class. If one of them differs, the run counts as another result. A run with the recorded result is compared in two more ways: by the contig lines and the records of its output, and by the message lines that the record keeps. The report counts both. The JSON report holds every run with its recorded values and its new values.

Here is the report of a run with bcftools 1.21 and HTSlib 1.21. The hosted workflow of this project made it.

```text
vcf-gauntlet rerun, version 0.3.0.dev0
Test files: 24 (the clean file and 23 defect files)
Tools found: 2 of 2 named with --tool

RESULT: 2 of 120 runs gave another result than the record.

TOOLS
bcftools
  Yours: bcftools 1.21
  Recorded: bcftools 1.25
  96 runs: 94 with the recorded result, 2 with another result.
  Of the 94: 0 wrote other output, 48 printed other messages.
htslib
  Yours: tabix (htslib) 1.21
  Recorded: tabix (htslib) 1.25
  24 runs: 24 with the recorded result, 0 with another result.

ANOTHER RESULT (2)
bcftools-norm on VG021 Genotypes written as dates
  Command: bcftools norm -f {reference} {input}
  Recorded: Stopped with an error (exit code 255)
  Yours: Finished, other output (differs). Records: 60 in the input, 1 in the output
  Last lines of your run:
    [E::vcf_parse_format_fill5] Invalid character '-' in 'GT' FORMAT field at chr1:292
    [E::vcf_parse_format_fill5] Invalid character '-' in 'GT' FORMAT field at chr1:466
    Lines   total/split/joined/realigned/removed/skipped:	1/0/0/0/0/0
  More: https://mrimis.github.io/vcf-gauntlet/defects/VG021.html#bcftools-norm
bcftools-norm-join on VG021 Genotypes written as dates
  Command: bcftools norm -m +any {input}
  Recorded: Stopped with an error (exit code 255)
  Yours: Finished, other output (differs). Records: 60 in the input, 1 in the output
  Last lines of your run:
    [E::vcf_parse_format_fill5] Invalid character '-' in 'GT' FORMAT field at chr1:292
    [E::vcf_parse_format_fill5] Invalid character '-' in 'GT' FORMAT field at chr1:466
    Lines   total/split/joined/realigned/removed/skipped:	1/0/0/0/0/0
  More: https://mrimis.github.io/vcf-gauntlet/defects/VG021.html#bcftools-norm-join

SAME RESULT, OTHER MESSAGES (48)
  The JSON report lists the recorded lines and your lines for every run. Write it with --json.

Cite: Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version 0.3.0.dev0. Zenodo. https://doi.org/10.5281/zenodo.25027971
For a methods section: The recorded commands of vcf-gauntlet 0.3.0.dev0 (https://doi.org/10.5281/zenodo.25027971) were run again with bcftools 1.21 and tabix (htslib) 1.21 on its 24 test files. 118 of 120 runs gave the recorded result.
Limits: each command ran once, on the small test files of the corpus. Another result does not say which of the two results is right. The record was made on Linux. Your own files may behave differently.
```

The command ends with status 0 when every run gave the recorded result, with 1 when at least one run gave another result and with 2 when no command was run. Each command runs once. Another result does not say which of the two results is right.

## Get the corpus

To build the corpus in your own project, use Python 3.11 or newer. This pip install needs Git on the machine.

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.2.0"
vcf-gauntlet build --out corpus
vcf-gauntlet verify corpus
```

To get a checkout with the generated files already in its corpus folder, clone the release tag.

```sh
git clone --branch v0.2.0 --depth 1 https://github.com/mrimis/vcf-gauntlet.git
cd vcf-gauntlet
python -m pip install -e .
```

[Download the clean VCF](https://mrimis.github.io/vcf-gauntlet/corpus/base.vcf), or [choose a defect](https://mrimis.github.io/vcf-gauntlet/index.html#summary) and use the download link on its page. For the whole checkout, follow the concept DOI to the [release archive on Zenodo](https://doi.org/10.5281/zenodo.25027971) and select version v0.2.0.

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
      - run: python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.2.0" pytest
      - run: vcf-gauntlet build --out vcf-gauntlet-corpus
      - run: vcf-gauntlet verify vcf-gauntlet-corpus
      - run: python -m pytest -q test_with_vcf_gauntlet.py
        env:
          VCF_GAUNTLET_CORPUS: vcf-gauntlet-corpus
```

## Read the published observations

Use the [message index](https://mrimis.github.io/vcf-gauntlet/messages.html) to find every observation that printed a particular line.

The catalogue lists defect definitions and the path for each VCF. [https://mrimis.github.io/vcf-gauntlet/data/catalogue.json](https://mrimis.github.io/vcf-gauntlet/data/catalogue.json)

Each line records a repair on a defect file or the clean base, with its steps and the result of the comparison. [https://mrimis.github.io/vcf-gauntlet/data/repairs.jsonl](https://mrimis.github.io/vcf-gauntlet/data/repairs.jsonl)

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
| `check` | What the checker looks for in a VCF supplied by the reader. |
| `fix` | What the fixer does with the defect in a VCF supplied by the reader. |
| `fixable` | Whether the fixer has a repair for this defect. |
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

### Repair fields

| Field | Meaning |
| --- | --- |
| `repair` | ID of the repair in the repairs file. |
| `title` | Title of the repair as recorded. |
| `tool` | Name of the tool configured for the repair. |
| `tool_version` | Version line selected from the version command’s combined stdout and stderr. |
| `file` | Path of the input VCF relative to the corpus folder. |
| `defect_id` | Catalogue ID for the input, or null for the clean base. |
| `input_sha256` | SHA-256 digest of the input VCF bytes. |
| `steps` | Configured command steps in execution order, with placeholders as written. |
| `steps[].args` | List of arguments for one command, starting with the executable. |
| `steps[].stdout` | Optional destination for that step’s standard output. |
| `status` | How the repair ended, recorded as exit0, nonzero, signal or timeout. |
| `exit_code` | Exit code of the last step run, a negative signal number for a signal, or null for a timeout. |
| `failed_step` | Number of the first unsuccessful step, counting from one, or null when all steps succeeded. |
| `output_detail` | Comparison with the clean base, or null when the repair gave no output. |
| `output_detail.record_count` | Number of records in the output VCF. |
| `output_detail.records_vs_base` | Whether the ordered records are identical to, equivalent to, or different from the clean base records. |
| `output_detail.contigs_vs_base` | Whether the ordered contig IDs and lengths match the clean base. |
| `output_detail.final_newline` | Whether the output ends with a line feed. |
| `output_detail.identical_to_base` | Whether the output equals the clean base byte for byte. |
| `equals_base` | Whether the repair exited zero and its output has identical or equivalent records, matching ordered contig IDs and lengths, and a final line feed. |
| `stderr_tail` | Last three retained stderr lines, or fewer if fewer were retained. |

### Repair fields in environment.json

| Field | Meaning |
| --- | --- |
| `repairs_sha256` | SHA-256 digest of the repairs TOML file used for this run. |
| `repair_tool_versions` | Version line recorded for each tool used by the repairs, keyed by tool name. |

## Pin a release and cite it

Pin v0.2.0 in your tests to keep using these files. File contents can change between releases. A defect ID keeps its meaning for good.

Mrinal Mishra. *vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour*. Dataset, version 0.2.0. Zenodo. https://doi.org/10.5281/zenodo.25027971. This DOI stands for all releases and always resolves to the latest one. Each release also has a DOI of its own, listed on that page. [Repository](https://github.com/mrimis/vcf-gauntlet) · [Citation metadata](https://github.com/mrimis/vcf-gauntlet/blob/main/CITATION.cff)
