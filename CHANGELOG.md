# Changelog

## Unreleased

- Added the reference header to the clean VCF and all eight derived files.
- Added `observe` and `results`, fake-tool harness tests, and a hosted Linux job for seven real-tool operations.
- Published 63 observations, their tool versions and package list, and the generated results table.

- Added the first eight synthetic defect files, catalogue entries, pure injectors and independent comparisons against the answer key.
- Extended build, verify and the manifest to cover defect files. Added the catalogue table generator and stricter TOML validation.
- Updated the clean multiallelic calls to exercise a `1/2` genotype and distinct sample rows.
- Limited push CI to `main`, updated both GitHub Actions and pinned development tools to the tested minor series.

## 0.0.1 · 2026-12-09

- Added the deterministic generator, five-contig reference, FASTA index and clean three-sample VCF.
- Added the catalogue schema, SHA-256 manifest, and commands to build and verify the corpus.
- Added tests for the answer key and a CI matrix for Linux, macOS and Windows.
