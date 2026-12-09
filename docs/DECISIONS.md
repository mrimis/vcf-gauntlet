# Decision log

## 2026-12-09 · Give every pseudo-random choice a stable address

A reader should be able to reproduce a published file from its seed on any supported Python version. Python guarantees continuity for the sequence produced by `random()` with a compatible seeder, while the algorithms behind higher-level selections may change. Drawing from a shared stream also makes every later choice depend on the number of earlier draws. [Python documentation, “Notes on Reproducibility”](https://docs.python.org/3/library/random.html#notes-on-reproducibility)

The generator hashes the seed, label and counter with SHA-256. A contig has its own sequence label, and record classes have distinct labels for their choices. Adding a new class or extending a contig can use fresh addresses without shifting previous draws. Explicit encodings and LF line endings keep the resulting bytes portable.

## 2026-12-09 · Keep provenance in the manifest

Only the VCF format identifier belongs in the VCF header as a version. The manifest holds the generator version, seed and relative payload paths so the FASTA and VCF bytes carry no installation or run metadata. The manifest lists hashes for the three payloads. Verification regenerates and compares the manifest too, avoiding a self-referential hash.

## 2026-12-09 · Name the paired FASTA in the VCF header

The reviewer reported that `vcf_validator` 0.10.2 accepted the clean base and warned that it lacked a reference entry. In the reviewer's repeat run the warning disappeared after adding `##reference=reference.fa`. The generator now writes that line immediately after `##fileformat` in the clean base. Every defect inherits it. The Task 3 observation for `ebi-vcf-validator` on `base.vcf` is the hosted check of the new header.

In the hosted run with that header, `vcf_validator` 0.10.2 returned exit code 0 and `warned` was false. Its report said the input file was valid. [Recorded observations](../results/observations.jsonl) · [Hosted run](https://github.com/mrimis/vcf-gauntlet/actions/runs/48354669414)

## 2026-12-09 · Supply the sequence dictionary, sample sex and validation options

The reviewer reported that PLINK 2 refused the clean base until the command supplied sample sex and `--split-par`. The `b38` setting is an arbitrary choice for this synthetic genome. In the reviewer's export, `--output-chr chrM` kept the input contig naming convention. The sample file records all three synthetic samples as female, consistent with their diploid calls on chrX. The generator checks those calls.

The reviewer also reported that samtools dict 1.25 produced the same sequence MD5 values, GATK 4.6.2.0 accepted the dictionary, and `--validation-type-to-exclude IDS` avoided a GATK warning about a missing dbSNP file. Task 4 records the configured commands, clean-base exit statuses, output comparisons and retained diagnostics. [Operation definitions](../tools/operations.toml) · [Observations](../results/observations.jsonl)

In the hosted run, `plink2-export` with the sample file and both chromosome options exited 0 on the clean base and wrote 60 records with CHROM values chr1, chr2, chr3, chrX and chrM. All four GATK operations exited 0 on the clean base. The warning flag for `gatk-validate` was false. [Recorded observations](../results/observations.jsonl) · [Hosted checks and clean output logs](https://github.com/mrimis/vcf-gauntlet/pull/4/checks)
