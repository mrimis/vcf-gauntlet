# vcf-gauntlet

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25027971.svg)](https://doi.org/10.5281/zenodo.25027971)

A Variant Call Format (VCF) file lists the genetic variants found in a group of samples. On its way from the sequencer to a result, the file passes through many programs. vcf-gauntlet is a set of small test files, each with one known defect, together with a record of what widely used tools did with each one. Its checker looks for the same defects in your own VCF, and its fixer repairs the ones that it safely can.

Try it in the browser, with nothing to install: [Check your VCF](https://mrimis.github.io/vcf-gauntlet/check.html). The file stays on your computer.

[23 defects](docs/CATALOGUE.md) · [11 tools](https://mrimis.github.io/vcf-gauntlet/) · [17 operations per file](docs/SUMMARY.md) · [408 observations](docs/RESULTS.md)

![Results for 23 defects, 11 tools, 17 operations and 408 observations](docs/overview.svg)

## Check your own VCF

Give the checker a VCF file. It looks for the defects of the catalogue, shows what it saw in your file, and shows what the recorded tools did with the test file that has the same defect.

```sh
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.3.0"
vcf-gauntlet check my.vcf.gz
vcf-gauntlet check my.vcf.gz --reference genome.fa
```

The command reads the file on your computer and sends nothing anywhere. Some checks need the reference genome that the file was made with. The check covers the defects of the catalogue and nothing else, so a file without a finding can still have other problems. [Usage guide](docs/USAGE.md)

## Fix what can be fixed

The fixer writes a repaired copy of your file and leaves your own file as it is. It repairs what it can repair without changing a position, an allele or a genotype, and it names the defects that it leaves.

```sh
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz --reference genome.fa
```

After a fix it reads its output back and compares it with the input, record by record. For 10 of the 12 defects that the fixer leaves, the list of repairs holds a command of another tool that was run on the test file and gave back the clean file. [Repairs with other tools](docs/REPAIRS.md) [Usage guide](docs/USAGE.md)

## More commands

These commands come with the same install.

```sh
vcf-gauntlet check-many calls/*.vcf.gz --reference genome.fa --out gauntlet
vcf-gauntlet explain --file error.log
vcf-gauntlet rerun
```

- `check-many` checks every VCF file that you name and writes one table, with a row for each file and a column for each defect. It also writes a table for MultiQC. [Check many files](https://mrimis.github.io/vcf-gauntlet/use.html#check-many)
- `explain` takes an error message of a tool and looks it up in the lines that the tools printed for the test files. It names the test files that gave the same message. [Look up an error message](https://mrimis.github.io/vcf-gauntlet/use.html#explain)
- `rerun` runs the recorded commands again with the tools on your computer and compares every run with the record. [Run the recorded commands with your own tools](https://mrimis.github.io/vcf-gauntlet/use.html#rerun)

## What it is for

Two VCF files can both look fine and still differ in small ways. One names a chromosome 1 and the other names it chr1. One counts positions from zero. One was saved by a Windows program. The next program may stop with an error, repair the file, or finish and pass the problem on. The last case is the hardest to notice, because the run looks like a success.

vcf-gauntlet works like a set of control samples for software that reads VCF. Each defect file is a clean file with one deliberate change. Each result records what one command did with one file.

- You have a VCF file. [Run the checker on it](docs/USAGE.md).
- You got an error message. Search the [message index](https://mrimis.github.io/vcf-gauntlet/messages.html) for a few words of it.
- You want to understand one defect. Open it in the [defect summary](https://mrimis.github.io/vcf-gauntlet/#defects).
- You pass files to other people. Read the [catalogue](docs/CATALOGUE.md) as a checklist.
- You write or run a pipeline. Follow the [usage guide](docs/USAGE.md).

vcf-gauntlet is a set of files and a record of results, and it comes with one small program. The program checks your own VCF for the defects of the catalogue and repairs the ones that it safely can. It also rebuilds the test files and checks them. It does not judge variants or samples.

## Use it in your own tests

Run your tool on the clean base and give each defect ID an expected outcome. Copy the pytest example into your test suite or run the files from a shell. The guide includes a GitHub Actions workflow that builds and verifies the pinned release. [Usage guide](docs/USAGE.md) · [Use the corpus on the site](https://mrimis.github.io/vcf-gauntlet/use.html)

## How to get and verify the corpus

The checkout includes the plain-text VCFs, reference, support files and a manifest of SHA-256 digests. Run these commands with Git and Python 3.11 or newer.

```sh
git clone https://github.com/mrimis/vcf-gauntlet.git
cd vcf-gauntlet
python -m pip install -e .
vcf-gauntlet verify corpus
```

Verification rebuilds the corpus from the recorded seed and checks the committed files byte for byte. To generate a separate copy, run `vcf-gauntlet build --out my-corpus`.

## How to read a result

Find a corpus file in the row labels and an operation in the column headings. The cell shows the exit status or, when the operation produced a VCF successfully, how it compares with the input, the clean base or the operation’s output on the clean base. A `(w)` suffix means a retained diagnostic matched the operation’s warning pattern. [Comparison rules and status definitions](docs/METHOD.md)

## How to reproduce the results

Run the pinned tools on the corpus and compare the observations with the committed results. The reproduction commands also rebuild the results tables, summary and offline site. [Reproducing the results](docs/METHOD.md#reproducing-the-results)

## How to add a tool

Define an operation with its version command and arguments in `tools/operations.toml` and pin the tool’s package in `tools/environment.yml`. The contribution guide describes the fields and how the hosted workflow republishes the results. [Contributing](CONTRIBUTING.md)

## Limits

The reference is a synthetic mini-genome with human-like contig names. There are three samples and one clean base. Each cell is one command on one file with one tool version. An exit status or an output comparison is an observation and not a verdict on a tool. A tool with built-in knowledge of the human genome may treat these synthetic coordinates in a special way.

## Related work

Acidbio tested BED interoperability by running real tools on a shared collection of inputs and recording their responses. vcf-gauntlet follows this approach for VCF and plans to add output-correctness checks. [Niu et al., 2022 (PMC9237710)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9237710/) · [Roadmap](docs/ROADMAP.md)

The samtools/hts-specs repository includes syntax tests for VCF. In December 2026, we searched for a public VCF corpus covering compatibility cases such as disagreement with a reference or the next tool in a pipeline. We found none in that search. [hts-specs VCF tests](https://github.com/samtools/hts-specs/tree/master/test/vcf) · [VCF 4.2 specification](https://samtools.github.io/hts-specs/VCFv4.2.pdf)

## How to cite

Mrinal Mishra. *vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour*. Dataset, version 0.3.0. Zenodo. https://doi.org/10.5281/zenodo.25027971. This DOI stands for all releases and always resolves to the latest one. Each release also has a DOI of its own, listed on that page. [Repository](https://github.com/mrimis/vcf-gauntlet) · [Citation metadata](https://github.com/mrimis/vcf-gauntlet/blob/main/CITATION.cff)

## Licences

The code is licensed under MIT. The corpus, catalogue and results are licensed under CC BY 4.0. [Code licence](LICENSE) · [Data licence](LICENSE-DATA)
