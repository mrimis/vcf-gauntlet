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

## 2026-12-09 · Display the recorded text

Readers can compare each version line and diagnostic on the site directly with its observation in the published JSON. The site escapes source text for HTML and preserves dates, paths and all other characters in that text. The generator supplies no date or machine path of its own. [Recorded observations](../results/observations.jsonl) · [Site tests](../tests/test_site.py)

## 2026-12-09 · Describe the dataset in both citation files

Zenodo's GitHub release importer reads the title, authors, abstract, keywords, license and message from `CITATION.cff`. Its CFF schema omits the record type, and the default release metadata uses the software type. When a repository supplies `.zenodo.json`, Zenodo uses it in preference to `CITATION.cff`. We set `upload_type` to `dataset` in `.zenodo.json` and test that the two files agree on the facts they share. [Zenodo CFF schema](https://github.com/zenodo/zenodo-rdm/blob/7f80f79f2698d26c7399891edf90b93142b1a6b3/site/zenodo_rdm/vcs/schemas.py#L66-L81) · [Zenodo metadata selection](https://github.com/zenodo/zenodo-rdm/blob/7f80f79f2698d26c7399891edf90b93142b1a6b3/site/zenodo_rdm/vcs/release.py#L144-L152) · [InvenioRDM default release metadata](https://github.com/inveniosoftware/invenio-rdm-records/blob/b7e90dff1fcb544d78d02f486e5c311d5f51bf57/invenio_rdm_records/services/vcs/metadata.py#L75-L86)

## 2026-12-09 · Pin adoption examples to a released tag

A reader can reproduce the examples with the latest published release even when the development branch contains newer commands or data. The package records that tag in `LATEST_RELEASE`. The guide and example workflow use it for installation, and the adoption job on Ubuntu installs the tag from GitHub to exercise the same commands as a reader. [Example workflow](../examples/github-actions.yml) · [Hosted check](../.github/workflows/ci.yml)

## 2026-12-10 · Give the five result groups stronger fills

A reader should tell the five result groups of the overview picture apart at a glance, also with red-green colour blindness and in dark mode. The reviewer chose ten fills, five for light mode and five for dark mode. A test checks that each fill has a contrast ratio of at least 7 with the letter ink, by the definition of WCAG 2.2 (https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio). The reviewer measured how far apart the fills are as distances in the OKLab colour space (https://bottosson.github.io/posts/oklab/), times 100, for normal vision and for simulated protanopia and deuteranopia with the matrices of Machado, Oliveira and Fernandes (https://doi.org/10.1109/TVCG.2009.113). In light mode the smallest distance between two groups rose from 3.8 to 9.1 for normal vision, from 2.3 to 9.1 for protanopia and from 2.7 to 8.8 for deuteranopia. In dark mode it rose from 4.2 to 10.0, from 2.2 to 7.0 and from 2.4 to 7.3. The lowest contrast ratio of the letters went from 9.4 to 7.2 in light mode and from 7.3 to 7.2 in dark mode. No test in this repository repeats the distance measurements. The letter in each cell still names its group without colour.

## 2026-12-10 · Give one DOI in every citation line

The README, the guide, the About page and the reports of the checker and the fixer give the same DOI, the one that stands for all releases, together with the version that is cited. A reader then finds one DOI wherever the project asks for a citation, and the citation line needs no change after a release is archived. Each release keeps a DOI of its own on Zenodo, and the changelog records it.

## 2026-12-10 · Name a tag only after it exists

Until the tag v0.2.0 is published, every install line, clone line and pin in the repository names main or v0.1.0, so that each published command works at every commit. The release text under docs/releases names its own tag, because it is published together with that tag. After the release, a follow-up change moves LATEST_RELEASE and the pinned lines to the new tag and records the date and the DOI of the release in the changelog.

## 2026-12-10 · Tell a development copy from a release

After release 0.2.0 the main branch keeps changing. Its package version is now 0.3.0.dev0, so that a report, a manifest or a results file from the main branch cannot be taken for release 0.2.0. The citation lines of the README, the guide, the About page and CITATION.cff name the latest release, because that is what Zenodo holds. A release text is frozen once its tag exists. The tests compare it with the README, the data and the site only while its release is being prepared.

## 2026-12-10 · Give R an environment of its own

R cannot be installed into the environment of the other tools. On 2026-12-10 the solver reported that bcftools 1.25 needs gsl 2.6 and pysam 0.24.1 needs libdeflate 1.25, and it found no build of r-base 4.3, 4.4 or 4.5 that fits, because each needs gsl 2.7, libdeflate 1.27 or icu 73. So vcfR is pinned in tools/environment-r.yml. An operation names that environment with the field env, and the harness puts the bin folder of the environment first on PATH for that operation alone. The hosted job records the package list of the second environment as results/conda-packages-r.txt.

## 2026-12-10 · Read with scikit-allel and write no VCF

scikit-allel reads a VCF into arrays. The operation calls read_vcf with all fields and writes three lines about what came back: the number of variants, the sample names and the names of the arrays. These lines are a report of the script and not messages of scikit-allel. The operation writes no VCF, so its output class is none. The function write_vcf of scikit-allel is not used, because its documentation calls it preliminary and says that it does not support sample data (https://scikit-allel.readthedocs.io/en/stable/io.html#allel.write_vcf).

## 2026-12-10 · Narrow the cells of the phone-size picture

With 17 operations the phone-size picture no longer fits cells of 15 units. The cell width is now the largest whole number from 15 down to 12 that fits, and the column labels shrink with it. The reviewer looked at the result at a width of 390 px.

## 2026-12-10 · Write the spreadsheet defect the way Excel shows a date

A spreadsheet can read a genotype such as 1/2 as a month and a day. Microsoft's help page gives the example that 12/2 changes to 2-Dec (https://support.microsoft.com/en-US/Excel/stop-automatically-changing-numbers-to-dates). VG021 uses that form: the day, a hyphen and the month name. Other programs write dates in other forms. The checker looks for this form only.

## 2026-12-10 · Leave a record with a dot in ALT out of the allele-number check

The hts-specs test suite lists a file under passed in which a record with a dot in ALT has the genotype 0|1 (https://github.com/samtools/hts-specs/blob/510c107ba89aa13113818c9e4fa3071283cb7f7b/test/vcf/4.2/passed/passed_body_alt.vcf). So VG022 does not count such a record.

## 2026-12-10 · Count INFO values for the types Integer and Float only

The hts-specs test suite lists a file under passed in which a String field declared with Number=1 holds a comma inside its text (https://github.com/samtools/hts-specs/blob/510c107ba89aa13113818c9e4fa3071283cb7f7b/test/vcf/4.2/passed/passed_body_info.vcf). So VG023 reads only fields of the types Integer and Float. It skips a Number of G and a Number that is a dot.

## 2026-12-10 · Screen the sample columns as whole text

VG021 and VG022 need the genotype of every sample. Splitting every record into samples would slow the checker on files with many samples. So the checker first screens the sample columns of a record as one text and splits only a record that the screen flags. On 2026-12-10 the reviewer timed the scan before and after this change: 0.3 and 0.5 seconds for a file with 50,000 records and 500 samples, and 2.9 and 3.7 seconds for a file with 1,000,000 records and 3 samples.

## 2026-12-10 · Keep script reports out of the message index and machine paths out of the results

The operation scikit-allel-read runs a script of this project, and the script writes the report. So the message index leaves that report out, and the page of a file shows it as a script report. scikit-allel prints its warnings with the path of its installation and with a NUL character after the contig name. The operation keeps only the warning lines and removes the path and the NUL character, so that a recorded line is the same on every machine.

## 2026-12-10 · Compare a rerun with the record at three levels

A rerun compares each run with its recorded row. Status, exit code, failed step and output class decide whether the run counts as another result, and only they set the exit status of the command. The SHA-256 of the output and the message lines are compared as well and are counted in the report. Message lines change often between versions: in the recorded example with bcftools 1.21, 48 of the 94 runs with the recorded result printed other messages (results/rerun-example.txt).

## 2026-12-10 · Run each command once in a rerun

The harness runs every command twice and stops when the two runs differ. A rerun compares with a record that has passed that test. So it runs each command once.

## 2026-12-10 · Take every tool of a rerun from PATH

The record uses a second environment for vcfR, because R cannot be installed next to the other pinned tools. A user's tools are where the user put them. So the command rerun has no option for environments and takes every program from PATH. A tool counts as found when its version command starts, ends with status 0 and prints a version line.

## 2026-12-10 · Keep one recorded rerun with older versions as the example

The usage guide shows a real report. The hosted workflow makes it with bcftools 1.21 and HTSlib 1.21 in an environment of its own, tools/environment-rerun.yml, and compares it with results/rerun-example.txt. The comparison leaves out the three lines that hold the version of vcf-gauntlet.

## 2026-12-10 · Put the recorded commands and their scripts into the package

The command rerun needs tools/operations.toml and the four scripts of tools/scripts. The wheel now holds them in the folder _tools. The command stops when the SHA-256 of the operations file differs from operations_sha256 of the record.

## 2026-12-10 · Compare the outputs of a rerun by their digest

The first form of the rerun compared the whole output detail of a run with the recorded one. The detail also holds the comparison with the output of the clean file. So a run on a defect file could count as other output when only the output of the clean file had changed. A rerun now compares the comparison_sha256 of the two outputs, which covers the contig lines and the records of that output alone.

## 2026-12-10 · Match messages by their words

A message of a tool holds names and numbers of the file at hand. The command explain replaces them by a mark before it compares two lines: file names, quoted texts, alleles, dates as a spreadsheet writes them, positions, contig names that start with chr, single bases and numbers. Digits at the end of a name are dropped, so that tbx_index_build3 and tbx_index_build count as one name. The rules are regular expressions in the module of the command, and tests hold the forms of the recorded lines.

## 2026-12-10 · Report three kinds of match and name the kind

A line matches a recorded kind of line in one of three ways: by the same form, as a longer or shorter form with at least four words in one run, or by a score of 0.7 or more. Only the strongest way is reported. On 2026-12-10 the reviewer ran 23,227 text strings from the sources of the eleven recorded tools through the matcher. 17 had the form of a recorded line, 45 were a longer or shorter form of one, 24 were similar to one and 23,141 had no match. About half of the 24 similar ones are a recorded message in other words. The others belong to a neighbouring case, such as the FORMAT form of a recorded INFO message. So the report names the kind of match, shows the recorded line and gives the score.

## 2026-12-10 · Leave traceback lines out of the lookup

The record keeps the last three stderr lines of a run. For pysam and cyvcf2 these can be lines of a Python traceback. They start with white space and show code of a script or of a library. The command explain leaves a recorded line that starts with a space or a tab out of the lookup. The message index still lists it.

## 2026-12-10 · List no test file for a line of the clean file

14 of the 67 recorded kinds of lines were printed for the clean file as well. Such a line does not point to a defect. For a match with such a kind the report says so and lists no test file, as the message index says on its page.

## 2026-12-10 · Read the end of a long input

The command explain reads at most the last 10,000 lines of its input and the first 2,000 characters of a line. The lines that the record keeps are the last lines of a run, so the end of a log is the part to read.

## 2026-12-10 · Give many files a command of their own

The command check reads one file, and its report describes that file. A run over many files needs another report, which is one table. So check-many is a command of its own, and check keeps its form. It runs the same check on each file.

## 2026-12-10 · Write the table for MultiQC as custom content

MultiQC reads a file whose name ends in _mqc.json as custom content (https://docs.seqera.io/multiqc/custom_content/). So the table needs no plugin. It is a table with the id vcf_gauntlet. MultiQC joins files with the same id, so a pipeline can write one file for each VCF with check --multiqc. On 2026-12-10 the reviewer read the table with MultiQC 1.14, 1.21 and 1.35. All three gave the same rows and cells.

## 2026-12-10 · Name a row after its file

MultiQC shortens file names in its own way, and other tools in the same report get the same short names. So a row is named after its file. When two files have the same name, folder names are put in front until the names differ. MultiQC can still give two files the same short name. On 2026-12-10 the reviewer saw 1,359 public test files become 1,346 rows in MultiQC 1.35. With its option --fullnames it kept all 1,359.

## 2026-12-10 · Keep one text report for each file

The JSON report of check has about 31,000 bytes for one file, because it holds the recorded results for every defect. The text report has about 3,500. So check-many writes the text report of each file and one summary.json for all. The JSON report of one file comes from check --json.

## 2026-12-10 · Go on after a file that cannot be read

One unreadable file should not cost the results of the others. check-many writes the reason into the row of the file and goes on. It ends with status 2, so that a pipeline notices.

## 2026-12-10 · Give no count of skipped checks for many files

The report of check says how many checks need a reference. That number belongs to the file at hand. The report of check-many covers many files, so its Reference line says only that the checks that need a reference did not run. The table has the number for each file in the column not_checked.

## 2026-12-10 · Carry the unreadable lines into the table

The report of check counts the lines after the header that it could not read as records. A file with such lines can have no finding and still be damaged. So the table of check-many has the column unreadable_lines, and its report says in how many files such lines were seen. On 2026-12-10 the reviewer saw such lines in 9 of 1,355 public test files.

## 2026-12-10 · Judge a request by the page state at the moment it is sent

The browser tests compared the time at which the test server received a request with the times of the runs on the page. These are two clocks. At 2026-12-11 04:41 UTC the Firefox step failed once on main and passed in a second attempt on the same commit (https://github.com/mrimis/vcf-gauntlet/actions/runs/48714899415). It reported the download of the demo index as a request during a run, while the trace showed the state loading for that request. On 2026-12-10 the reviewer measured 2 to 5 ms between the arrival of that file and the start of the run in Chromium, Firefox and WebKit. With the page clock set back by 10 ms the comparison failed in all three browsers. So a request that the browser reported is now judged by the page state at the moment before it is sent, which needs no clock. An arrival that no reported request accounts for is still judged by its arrival time.

## 2026-12-11 · Show new commands in the README after their release

The install line of the README names the latest release, and it moves to a new tag only after that tag exists. The commands rerun, explain and check-many are not in release 0.2.0. So the README and the front page describe them in the change that follows release 0.3.0, together with the new install line. Until then the usage guide describes them, each with a note on how to install the development version.

## 2026-12-11 · Keep the finished folder when the report cannot be printed

check-many prints its report after the output folder has its final name. The first form of the command removed that folder again when the printing failed, for example into a pipe whose reader had gone. The folder is complete at that moment, and the table in it says what the report says. So the folder now stays, and the command still ends with status 2 and the error line. The command check has always kept its JSON report in the same case. Before the folder has its final name, an error or a stop signal still leaves nothing behind.

## 2026-12-11 · Keep the release version in the change that follows a release

The change that follows release 0.3.0 moves the install lines and the pins to the new tag, records the date and the DOI of the release, and describes the new commands in the README and on the front page. It changes no corpus file and no results file, and the commands check, check-many, fix, explain and rerun report what they report in the release. So the package version stays 0.3.0, and the site and the page in the browser keep naming the release that Zenodo holds. The development version starts with the next change to one of these commands, to the corpus or to the results.

## 2026-12-11 · Show the newer commands in one short section

The README and the front page lead with the checker and the fixer. The commands check-many, explain and rerun follow in one short section, More commands, with one command line each and a link to their section of the guide. The guide stays the one place that describes their options and their reports. The front page no longer says how many things the program does, because that count went out of date with each new command.

## 2026-12-12 · Publish the package on PyPI

The program pip looks at PyPI first. From release 0.3.1 on, a workflow uploads the source archive and the wheel of each release to PyPI. It runs when a release is published, and it builds the files from the tag. PyPI trusts this one workflow of this repository, so the repository stores no password. The install line of the README, the front page and the guide becomes python -m pip install vcf-gauntlet, and the install no longer needs Git. A pinned install names a version only after that version is on PyPI.

## 2026-12-12 · Show the README on PyPI with links to the release

PyPI shows the README of a release as the description of the package. It does not resolve links to files of the repository. So the build rewrites every relative link of the README to the same file at the tag of the release, and the picture to its raw file at that tag. The README in the repository keeps its relative links. Before an upload, a check compares the description in the built files with the README, link by link.

## 2026-12-12 · Name both licences in the package metadata

The wheel holds code and data: the catalogue, the observations and the recorded repairs travel with the program. The code is under MIT and the data is under CC BY 4.0. So the licence expression of the package is MIT AND CC-BY-4.0, and both licence files are in the wheel.

## 2026-12-12 · Install the examples from PyPI

The example workflow and the hosted job of the adoption example install the latest release from PyPI, with the version pinned. The install needs no Git, and it takes the same files that a user gets. The clone line of the guide still names the tag, because a clone is the way to the whole checkout. The note for a command that is newer than the latest release still installs from the main branch, because that code is not on PyPI.
