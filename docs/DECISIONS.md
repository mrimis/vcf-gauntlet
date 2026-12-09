# Decision log

## 2026-12-09 · Give every pseudo-random choice a stable address

A reader should be able to reproduce a published file from its seed on any supported Python version. Python guarantees continuity for the sequence produced by `random()` with a compatible seeder, while the algorithms behind higher-level selections may change. Drawing from a shared stream also makes every later choice depend on the number of earlier draws. [Python documentation, “Notes on Reproducibility”](https://docs.python.org/3/library/random.html#notes-on-reproducibility)

The generator hashes the seed, label and counter with SHA-256. A contig has its own sequence label, and record classes have distinct labels for their choices. Adding a new class or extending a contig can use fresh addresses without shifting previous draws. Explicit encodings and LF line endings keep the resulting bytes portable.

## 2026-12-09 · Keep provenance in the manifest

Only the VCF format identifier belongs in the VCF header as a version. The manifest holds the generator version, seed and relative payload paths so the FASTA and VCF bytes carry no installation or run metadata. The manifest lists hashes for the three payloads. Verification regenerates and compares the manifest too, avoiding a self-referential hash.

## 2026-12-09 · Name the paired FASTA in the VCF header

The reviewer reported that `vcf_validator` 0.10.2 accepted the clean base and warned that it lacked a reference entry. In the reviewer's repeat run the warning disappeared after adding `##reference=reference.fa`. The generator now writes that line immediately after `##fileformat` in the clean base. Every defect inherits it. The Task 3 observation for `ebi-vcf-validator` on `base.vcf` is the hosted check of the new header.

In the hosted run with that header, `vcf_validator` 0.10.2 returned exit code 0 and `warned` was false. Its report said the input file was valid. [Recorded observations](../results/observations.jsonl) · [Hosted run](https://github.com/mrimis/vcf-gauntlet/actions/runs/48354669414)
