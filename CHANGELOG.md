# Changelog

## Unreleased

- The example workflow and the hosted job of the adoption example install release 0.3.1 from PyPI. The clone line of the guide names the tag v0.3.1.
- The description for PyPI also gets its links right when a picture stands inside a link.

## 0.3.1 · 2026-12-12

The package is on PyPI. The program, the corpus, the catalogue and the results are those of release 0.3.0.
Archived at https://doi.org/10.5281/zenodo.25135764. On PyPI at https://pypi.org/project/vcf-gauntlet/0.3.1/.

- A workflow publishes the package on PyPI when a release is published. It builds the source archive and the wheel from the tag and uploads them without a stored password.
- The install line of the README, the front page and the guide is now python -m pip install vcf-gauntlet. The install no longer needs Git.
- The description of the package on PyPI is the README. Its relative links and its picture point at the tag of the release.
- The package metadata names both licences, MIT for the code and CC BY 4.0 for the data. It links to the guide, the issue tracker, the changelog and the DOI.
- A hosted job builds the source archive and the wheel on every change and checks them.
- The install lines, the example workflow and the hosted job of the adoption example name release 0.3.0. The pytest example covers all 23 defects.
- The README and the front page describe the commands check-many, explain and rerun in a new section, More commands.

## 0.3.0 · 2026-12-11

Three more defects, two more tools, and the commands check-many, explain and rerun, with a table for MultiQC.
Archived at https://doi.org/10.5281/zenodo.25082811.

- Added the command check-many. It checks many VCF files and writes a folder with one table of files and defects, as summary.tsv and summary.json, the text report of each file and a table for MultiQC.
- Added the option --multiqc to check. It writes the result of one file as a table for MultiQC.
- The hosted workflow reads both tables with MultiQC 1.35 and compares every cell.
- The browser tests judge a request by the page state at the moment before the browser sends it. The arrival time decides only for an arrival that no request of the browser accounts for.

- Added the command explain. It looks up a message of a tool in the recorded lines and names the test files that gave the same message, a longer or shorter form of it or a similar one. It takes the message as words, from a file or from the standard input, and --json writes the report for programs.
- Corrected the count of other output in rerun. A run on a defect file was counted when only the output of the clean file had changed.

- Added the command rerun. It runs the recorded commands again with the tools on your PATH and compares every run with the record. The option --tool limits the run to named tools, and --json writes every run with its recorded and its new values.
- The package now holds the recorded commands and their scripts.
- The usage guide shows a recorded rerun with bcftools 1.21 and HTSlib 1.21. The hosted workflow makes it again in every run and compares it.

- Added three defects: genotypes written as dates (VG021), a genotype with an allele number that the record does not have (VG022) and an INFO field with another number of values than declared (VG023). The checker looks for all three. The results hold 408 observations.
- Recorded two more repairs. One turns the dates back into genotypes. One keeps one of two equal DP values.
- The message index no longer lists the report lines that one of the project's own scripts writes. The page of a file shows them as a script report.

- Added two readers to the table: vcfR with read.vcfR and write.vcf, and scikit-allel with read_vcf. The results hold 357 observations of 17 operations by 11 tools.
- An operation can name a second tool environment. vcfR runs in an environment of its own, because R cannot be installed next to the other pinned tools.
- The phone-size overview narrows its cells when more operations are shown. An observation with an output shows the number of records in the input and in the output.

- Marked the main branch as development version 0.3.0.dev0. Citation lines name the latest release, and a published release text is no longer compared with later data.

## 0.2.0 · 2026-12-10

The checker, the fixer, the recorded repairs and the page that runs the checker and the fixer in the browser.
Archived at https://doi.org/10.5281/zenodo.25067645.

- Gave the five result groups stronger fills in the overview picture and in the result tables, with a tested contrast ratio of at least 7 for the letters.
- The README and the guide now cite the DOI that stands for all releases, as the reports of the checker and the fixer do.
- Run the checker and fixer in the browser using the pinned Pyodide runtime, with local file access and downloadable reports.
- Preserve inherited ignored signals when starting a check or fix, including hangups ignored by `nohup`.

- Show recorded commands with POSIX shell quoting so their arguments survive copying from the site.
- Clean up interrupted checks and fixes, and explain read-only output folders and insufficient disk space.

- Record repair commands on paired clean and defect files. Publish comparisons in the repair table, on defect pages and in checker and fixer reports.
- Support output folders without hard links, report unwritable folders, count the final bare carriage return in a combined line-ending repair, and discard working files after their last use.

- Added `vcf-gauntlet fix` to repair file representation and verify the output. Both the checker and the fixer include a citation and methods text in their reports.

- Added `vcf-gauntlet check` for local VCF files, with reference-aware findings, recorded tool outcomes and JSON reports. The front page and usage guide show a report generated from the corpus.
- Adjusted the wide overview so tool connectors clear neighbouring labels.

- Rewrote the front page and README for researchers, with three recorded examples and a glossary on the site.
- Added a compact overview for phones and tablets, full titles in the wide picture, and jumps to each tool in the message index.
- Added the `overview` command and a picture of all observations in the README and on the site.
- Added a message index linking retained stderr and report lines to their observations.
- Added a guide and runnable pytest, shell and GitHub Actions examples for testing a tool against the released corpus.
- Published the catalogue, observations and environment as downloadable data alongside the offline site.

## 0.1.0 · 2026-12-10

First public release.
Archived at https://doi.org/10.5281/zenodo.25027972.

- Added a clean base page, numbered VCF differences and direct links from results to the recorded commands and diagnostics.
- Preserved tool version lines and diagnostics verbatim in the site and improved the results tables on small screens.
- Added matching Zenodo and citation metadata and instructions for reproducing the hosted results.

- Added the `site` command for an offline website and the `summary` command for per-defect observation counts.
- Added pull request site previews and GitHub Pages deployment on pushes to main.
- Rewrote the README for first-time users, documented contributions and added citation and package metadata.

- Added twelve catalogue entries and generated defects, VG009 through VG020, with independent checks for the permitted differences.
- Added the `bcftools-norm-join` operation and limited the hosted macOS matrix to the newest stable Python.
- Published 315 observations covering all fifteen operations on the clean base and twenty defect files.

- Added a sequence dictionary and PLINK sample file to the generated corpus, with a chrX diploidy check for female samples.
- Extended the harness to compare file outputs, each operation's clean run and core variant fields. Added per-tool results tables.
- Published 126 hosted observations across fourteen operations, including seven from GATK, PLINK 2, pysam and cyvcf2.

- Added the reference header to the clean VCF and all eight derived files.
- Added `observe` and `results`, fake-tool harness tests, and a hosted Linux job for seven real-tool operations.
- Published 63 observations, their tool versions and package list, and the generated results table.

- Added the first eight synthetic defect files, catalogue entries, pure injectors and independent comparisons against the answer key.
- Extended build, verify and the manifest to cover defect files. Added the catalogue table generator and stricter TOML validation.
- Updated the clean multiallelic calls to exercise a `1/2` genotype and distinct sample rows.
- Limited push CI to `main`, updated both GitHub Actions and pinned development tools to the tested minor series.

- Added the deterministic generator, five-contig reference, FASTA index and clean three-sample VCF.
- Added the catalogue schema, SHA-256 manifest, and commands to build and verify the corpus.
- Added tests for the answer key and a CI matrix for Linux, macOS and Windows.
