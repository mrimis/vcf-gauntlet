# vcf-gauntlet

A public corpus of small VCF files with known defects, plus a table of how real tools react to each one.

**Pre-alpha · 0.0.1.** The corpus contains a 60-record clean answer key for three synthetic samples on a 19,000-base reference, plus eight files that each change one condition. The harness covers fourteen operations from nine tools. [Browse the eight defects](docs/CATALOGUE.md) · [Read the results by tool](docs/RESULTS.md)

## Try the corpus

From a checkout with Python 3.11 or newer, install the generator and check the committed files.

```sh
python -m pip install -e .
vcf-gauntlet verify corpus
```

To regenerate a copy, run `vcf-gauntlet build --out my-corpus`. It writes the reference FASTA, its index and sequence dictionary, the sample sex file, the clean VCF, the eight defect VCFs and the manifest. The canonical seed is `vcf-gauntlet`. Pass `--seed TEXT` to build a separate corpus with different synthetic bases and calls. The manifest identifies the seed and generator version and gives the defect ID, SHA-256 digest and byte count for each payload. Verification also checks the manifest itself against a fresh build. Run `vcf-gauntlet catalogue --out docs/CATALOGUE.md` to regenerate the catalogue table.

## Reproduce the results

On a hosted Ubuntu runner, create the micromamba environment from `tools/environment.yml`, activate it and install the checkout with `python -m pip install .`. Run `vcf-gauntlet observe --operations tools/operations.toml --corpus corpus --out observed --require-clean-exit0 --check results` to require a successful clean-base run for each operation and compare the fresh observations with the published files. Run `vcf-gauntlet results --in observed --out tables.md` to regenerate the Markdown tables. [Hosted workflow](.github/workflows/ci.yml)

## Why test compatibility?

A VCF can make sense on its own yet disagree with a reference or another input. For example, a pipeline may receive variants on `1` and a FASTA headed `chr1`. The first eight cases cover contig naming and order, missing header declarations, unsorted records, REF mismatches, equivalent indel representations and line endings. Each entry describes what changes and whether evaluating it requires a reference.

In December 2026, we searched for a public VCF corpus covering these compatibility cases. We found none in that search.

## Four parts

| Part | What it contains |
| --- | --- |
| Catalogue | One TOML entry per defect, with a permanent ID and a statement of what a repair should recover. |
| Corpus | A synthetic reference, clean VCF and one generated file per defect. |
| Harness | Each tool's exact invocation and its response to each input. |
| Table | Published observations identified by tool version and corpus file. |

## Roadmap

| Release | Scope |
| --- | --- |
| v0.1 | Generator, catalogue schema, clean base and first 30 defects. |
| v0.2 | Harness, first five tools and published results table. |
| v0.3 | Website, 60 defects, 12 tools and scheduled re-runs. |
| v0.4 | Output-correctness checks against the answer key. |

[Roadmap checklist](docs/ROADMAP.md) · [Method](docs/METHOD.md) · [Design decisions](docs/DECISIONS.md)

## Related work

Acidbio tested BED interoperability by running real bioinformatics tools on a shared suite of inputs and collecting their responses. We follow that method for VCF and plan to add record-level output checks in v0.4. [Niu et al., 2022 (PMC9237710)](https://pmc.ncbi.nlm.nih.gov/articles/PMC9237710/)

The samtools/hts-specs repository includes VCF syntax test files. Our catalogue focuses on the additional context supplied by a reference genome and the next tool in a pipeline. [hts-specs VCF test files](https://github.com/samtools/hts-specs/tree/master/test/vcf) · [VCF 4.2 specification](https://samtools.github.io/hts-specs/VCFv4.2.pdf)

## Licensing and citation

The code uses the MIT license. The corpus, catalogue and results use CC BY 4.0. Cite the dataset using its citation metadata. [Code license](LICENSE) · [Data license](LICENSE-DATA) · [Citation](CITATION.cff)
