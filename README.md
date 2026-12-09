# vcf-gauntlet

A public corpus of small VCF files with known defects, plus a table of how real tools react to each one.

**Pre-alpha · 0.0.1.** The first dataset is the clean answer key. It contains 60 records for three synthetic samples on a 19,000-base reference. The defect catalogue is empty. Tool runs and the results table are planned for v0.2.

## Try the corpus

From a checkout with Python 3.11 or newer, install the generator and check the committed files.

```sh
python -m pip install -e .
vcf-gauntlet verify corpus
```

To regenerate a copy, run `vcf-gauntlet build --out my-corpus`. It writes `reference.fa`, the matching byte-offset index `reference.fa.fai`, `base.vcf` and `manifest.json`. The canonical seed is `vcf-gauntlet`. Pass `--seed TEXT` to build a separate corpus with different synthetic bases and calls. The manifest identifies the seed and generator version and gives SHA-256 digests and sizes for the three data files. Verification also checks the manifest itself against a fresh build.

## Why test compatibility?

A VCF can make sense on its own yet disagree with a reference or another input. For example, a pipeline may receive variants on `1` and a FASTA headed `chr1`. The planned cases cover contig naming and order, missing header declarations, unsorted records, REF mismatches and equivalent indel representations. Each case will describe its own syntax and reference requirements.

In December 2026, we searched for a public VCF corpus covering these compatibility cases. We found none in that search.

## Four parts

| Part | What it contains |
| --- | --- |
| Catalogue | One TOML entry per defect, with a permanent ID and a statement of what a repair should recover. |
| Corpus | A synthetic reference and clean VCF, followed in v0.1 by one generated file per defect. |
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
