# Decision log

## 2026-12-09 · Give every pseudo-random choice a stable address

A reader should be able to reproduce a published file from its seed on any supported Python version. Python guarantees continuity for the sequence produced by `random()` with a compatible seeder, while the algorithms behind higher-level selections may change. Drawing from a shared stream also makes every later choice depend on the number of earlier draws. [Python documentation, “Notes on Reproducibility”](https://docs.python.org/3/library/random.html#notes-on-reproducibility)

The generator hashes the seed, label and counter with SHA-256. A contig has its own sequence label, and record classes have distinct labels for their choices. Adding a new class or extending a contig can use fresh addresses without shifting previous draws. Explicit encodings and LF line endings keep the resulting bytes portable.

## 2026-12-09 · Keep provenance in the manifest

Only the VCF format identifier belongs in the VCF header as a version. The manifest holds the generator version, seed and relative payload paths so the FASTA and VCF bytes carry no installation or run metadata. The manifest lists hashes for the three payloads. Verification regenerates and compares the manifest too, avoiding a self-referential hash.
