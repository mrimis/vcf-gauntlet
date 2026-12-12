# Roadmap

Version 0.1.0 is the first public release.
Version 0.2.0 adds the checker, the fixer, the recorded repairs and the page that runs the checker and the fixer in the browser.
Version 0.3.0 adds three defects, two tools, and the commands check-many, explain and rerun, with a table for MultiQC.
Version 0.3.1 puts the package on PyPI. The program, the corpus and the results are those of 0.3.0.

## Corpus and catalogue

- [x] Build the deterministic mini-genome and generator.
- [x] Define and validate the TOML catalogue schema.
- [x] Commit the clean base, FASTA, FASTA index and manifest.
- [x] Generate the sequence dictionary and sample sex file and verify both against the manifest.
- [x] Generate, catalogue and verify VG001 through VG008, with an independent single-defect test for each.
- [x] Add VG009 through VG020, with single-defect tests and independent checksum targets.
- [ ] Complete the first 30 defects (20 of 30 implemented).

## Tool observations

- [x] Build the harness and test it with fake tools on all three platforms.
- [x] Run the first five tools on the clean base and eight defect files.
- [x] Publish the results table for all seven operations. [Results](RESULTS.md)
- [x] Publish 126 observations across fourteen operations, with one results table for each of the nine tools. [Results by tool](RESULTS.md)
- [x] Extend the published results to twenty defects and fifteen operations, including `bcftools norm -m +any`. [Results by tool](RESULTS.md)
- [x] Add the readers vcfR and scikit-allel, for 357 observations across seventeen operations and eleven tools.
- [x] Add the defects VG021 to VG023, for 408 observations of 24 files.

## Coverage and access

- [x] Explain the project in plain language on the front page.
- [x] Publish a phone-size edition of the overview picture.
- [x] Publish an overview picture of every recorded observation.
- [x] Link each retained tool message to the observations that printed it.
- [x] Publish the “Use the corpus” guide with runnable adoption examples and machine-readable data.
- [x] Generate an offline site with a summary by defect, results by tool, defect pages and VCF downloads.
- [x] Build a site preview for each pull request and configure deployment to GitHub Pages on pushes to main.
- [x] Publish the website.
- [x] Publish release 0.1.0 with a DOI.
- [x] Publish release 0.2.0 with a DOI.
- [x] Publish release 0.3.0 with a DOI.
- [x] Publish release 0.3.1 with a DOI and on PyPI.
- [x] Check a user's own VCF for the catalogued defects.
- [x] Check and fix a VCF in the browser.
- [x] Repair a user's own VCF where a repair changes no position, allele or genotype.
- [x] Compare a user's own tool versions with the record.
- [x] Look up a message of a tool in the recorded lines.
- [x] Check many files at once and write a table for MultiQC.
- [ ] Expand the catalogue to 60 defects.
- [ ] Expand to 12 configured tools (11 of 12 configured).
- [ ] Schedule re-runs.

## Output correctness

- [x] Compare repaired outputs with the clean answer key.
