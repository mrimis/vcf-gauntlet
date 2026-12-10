```text
TASK 21: two readers in the table, vcfR and scikit-allel

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-21.md, inside one fenced text block. Create no tag and no release. Do not change the version, LATEST_RELEASE, examples/ or docs/releases. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

WHAT THE REVIEWER FOUND IN TASK 20
Pull request #18 passes the review at commit f015ef7. Its tree equals the reviewer's rehearsal in every file that the prompt dictated. The tests changed as asked. The saved prompt equals the reviewer's. The five checks passed under Python 3.11 to 3.15 with 572 tests passed and 8 skipped. The build gave the results of the command line in Chromium, Firefox and WebKit. The live site equals the reviewer's build of main in all 69 files.

STEP 0: close Task 20
1. Read the hosted checks on pull request #18. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Make your local main match origin/main. The tree of origin/main must be 7ef876a73fbca948669ebc024a72ff99d090ebaf. Check it with "git rev-parse origin/main^{tree}". If it differs, stop and report.
3. Wait for the checks on main and for the Website workflow on main. All must pass. If a job of the Website workflow fails, run it again once. If a job still fails, stop and report.
4. Fetch https://mrimis.github.io/vcf-gauntlet/about.html. It must return HTTP 200 and hold the sentence "This site is built from development version 0.3.0.dev0." If it still shows the old page right after the deployment, wait one minute and fetch again, up to five times. If the condition still fails, stop and report.
5. Create the branch task-21-readers from main.

WHY
Many people read a VCF in R or in Python and never run a command-line tool on it. The table should show what the most used reader of each language does with every defect file. vcfR reads and writes VCF in R. scikit-allel reads VCF into arrays in Python.

WHAT THE REVIEWER TESTED BEFORE WRITING THIS
The reviewer ran both readers here on the clean base and on the 20 defect files, with the scripts and the entries of part B and with the present harness. Use these facts. Do not spend time finding them again.
1. R cannot be installed into tools/environment.yml. On 2026-12-10 the solver reported: bcftools 1.25 needs gsl 2.6, pysam 0.24.1 needs libdeflate 1.25, and it found no build of r-base 4.3, 4.4 or 4.5 that fits, because each needs gsl 2.7, libdeflate 1.27 or icu 73. So vcfR needs an environment of its own.
2. The file tools/environment-r.yml of A1 solves to 125 packages, with r-base 4.5.3 in the build hd9d65d3_7 and r-vcfr 1.16.0 in the build r45h6d565e7_1.
3. scikit-allel 1.3.13 can be added to tools/environment.yml. The solver then keeps the builds of the pinned tools: bcftools 1.25 h118bc1c_1, htslib 1.25 ha79157c_0, vcftools 0.1.17 pl5321h077b44d_0, vcf-validator 0.10.2 h7a61d87_0, gatk4 4.6.2.0 py310hdfd78af_0, plink2 2.0.0b1.post4 hea6131b_0, pysam 0.24.1 py311h5f69268_0, cyvcf2 0.35.0 py311h8f08f9c_0, gawk 5.4.2 h3da4d68_0 and python 3.11.17 h5f976f7_1_cpython.
4. The present harness ran both operations on the 21 files, twice each, in 101 seconds. The two runs agreed for every file. For this test the reviewer put the bin folder of the R environment last on PATH.
5. The version lines were "scikit-allel 1.3.13" and "vcfR 1.16.0 (R version 4.5.3 (2026-03-11))".
6. vcfr-roundtrip ended with status exit0 for all 21 files and printed nothing on stderr. The output class was equals_input for the clean base and for 18 defect files. For VG008 it was equals_base. For VG020 it was differs, and the output had 59 records where the input has 60.
7. scikit-allel-read ended with status exit0 and the output class none for all 21 files and printed nothing on stderr. The first report line was "variants 60", but "variants 61" for VG013 and "variants 62" for VG016 and VG017. The second line was "samples S1 S2 S3" for every file. The third line was "fields calldata/GT samples variants/ALT variants/CHROM variants/DP variants/FILTER_PASS variants/ID variants/POS variants/QUAL variants/REF variants/altlen variants/is_snp variants/numalt". For VG011 the third line was the same without "variants/DP".
8. With 17 operations the command "vcf-gauntlet overview --compact" stops with "Too many operations to fit legible cells in the compact overview". The wide picture needs no change. With the rule of C1 the cells are 12 units wide and the grid ends at 328 of the 340 units that it may use. The reviewer looked at that picture at a width of 390 px. Every letter and label was readable.
9. The reviewer merged the 42 rows of his own run into a copy of the tree of step 0.2, applied C1 and C3 and regenerated the documents. The 315 present rows, taken out of the new file in their order, were byte for byte the present file. All tests passed but two: test_overview_rejects_operations_that_do_not_fit for its compact case and test_recorded_repair_and_observation_versions. C1 and D3 say how they change.
10. Of the 204 rows that have an output, 4 have another number of records than their input: bcftools-norm-join for VG013, VG016 and VG017, and vcfr-roundtrip for VG020.

PART A: a second environment for the tools

A1. Add tools/environment-r.yml with exactly the lines between the two marker lines.
---- start of tools/environment-r.yml ----
name: vcf-gauntlet-r
channels:
  - conda-forge
dependencies:
  - r-base=4.5.3
  - r-vcfr=1.16.0
---- end of tools/environment-r.yml ----

A2. In tools/environment.yml add the dependency scikit-allel=1.3.13 as a new last line. Change nothing else in it.

A3. An operation and a repair may name an environment with the new optional field env. Its value is a name made of lower-case letters, digits and hyphens. The command "vcf-gauntlet observe" gets the option --env NAME=FOLDER, which may be given more than once. For an operation or a repair with env NAME, the harness runs the version command and every step with the folder FOLDER/bin put first on PATH. Every other operation runs as now. The recorded row does not change: it holds the steps as the file gives them.

A4. The command stops before it runs any tool, with a one-line message and the status of a usage error, when an operation or a repair names an environment that no --env option gives, when an --env option names an environment that no operation or repair uses, when a name is given twice, when a value has no "=" or an empty part, and when FOLDER/bin is not a folder.

A5. Tests with fake tools, on Linux, macOS and Windows. An operation with env sees FOLDER/bin first on PATH in its version command and in each step. An operation without env sees the PATH unchanged. Each case of A4 stops with its message before a tool runs. Use the Python interpreter as the fake tool, as the present tests do.

A6. The hosted job "Linux tool observations". Create the second environment from tools/environment-r.yml with micromamba under the name vcf-gauntlet-r. Record its package list in the artifact as conda-packages-r.txt, next to conda-packages.txt. Pass --env r=FOLDER to the observe command, with the folder of that environment as micromamba reports it. The comparison step of the job stays as it is.

A7. results/conda-packages-r.txt comes from the artifact, as conda-packages.txt does. Wherever the repository names or handles conda-packages.txt, name or handle the new file the same way.

A8. docs/METHOD.md, section "Reproducing the results": the commands create both environments and pass the --env option. CONTRIBUTING.md, section "Add an operation": the field env, and that a tool gets an environment file of its own only when it cannot be installed next to the others.

PART B: the two operations

B1. Add tools/scripts/roundtrip_vcfr.R with exactly the lines between the two marker lines.
---- start of tools/scripts/roundtrip_vcfr.R ----
# Read a VCF with vcfR and write it back with vcfR. write.vcf always writes gzip, so the bytes are unpacked unchanged afterwards.
args <- commandArgs(trailingOnly = TRUE)
vcf <- vcfR::read.vcfR(args[1], verbose = FALSE)
packed <- tempfile(fileext = ".vcf.gz")
vcfR::write.vcf(vcf, file = packed)
source <- gzfile(packed, "rb")
target <- file(args[2], "wb")
repeat {
  chunk <- readBin(source, "raw", 65536L)
  if (length(chunk) == 0L) break
  writeBin(chunk, target)
}
close(source)
close(target)
---- end of tools/scripts/roundtrip_vcfr.R ----

B2. Add tools/scripts/read_allel.py with exactly the lines between the two marker lines. The empty lines belong to the file.
---- start of tools/scripts/read_allel.py ----
import sys

import allel

callset = allel.read_vcf(sys.argv[1], fields="*")
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as report:
    if callset is None:
        report.write("read_vcf returned None\n")
    else:
        names = " ".join(repr(str(name))[1:-1] for name in callset["samples"])
        report.write(f"variants {len(callset['variants/POS'])}\n")
        report.write(f"samples {names}\n")
        report.write("fields " + " ".join(sorted(callset)) + "\n")
---- end of tools/scripts/read_allel.py ----

B3. Add these two entries at the end of tools/operations.toml, exactly as they stand between the two marker lines. The empty line between them belongs to the file.
---- start of the two entries ----
[[operation]]
id = "scikit-allel-read"
tool = "scikit-allel"
version_command = ["python", "-c", "import allel; print('scikit-allel', allel.__version__)"]
steps = [{ args = ["python", "{tools}/scripts/read_allel.py", "{input}", "{workdir}/report/read.txt"] }]
output = "none"
report_glob = "report/*.txt"

[[operation]]
id = "vcfr-roundtrip"
tool = "vcfR"
env = "r"
version_command = ["Rscript", "--vanilla", "-e", "cat(sprintf('vcfR %s (%s)\\n', as.character(packageVersion('vcfR')), R.version.string))"]
steps = [{ args = ["Rscript", "--vanilla", "{tools}/scripts/roundtrip_vcfr.R", "{input}", "{workdir}/out.vcf"] }]
output = "file"
output_file = "{workdir}/out.vcf"
---- end of the two entries ----

B4. Both scripts keep LF line endings on every platform. Add what .gitattributes needs for that.

PART C: pictures and pages

C1. The phone-size overview picture. Every operation gets the same cell width. It is the largest whole number of units from 15 down to 12 for which the grid fits between the row labels and the right margin, with 5 units between two tools as now. The column labels get a font size of the cell width minus 1, and at most 12. When a width of 12 does not fit, the present error is raised. Change the compact case of test_overview_rejects_operations_that_do_not_fit to the smallest number of operations that no longer fits. Add a test with 17 operations of 11 tools: the cell width is 12, the label size is 11 and the grid ends at or before 340.

C2. The observation block of a defect page and of base.html. For each observation that has an output, add one fact after "Warned". Its label is "Records". Its value is "<m> in the input, <n> in the output", where m is the number of records of the corpus file and n is record_count of the observation. An observation without an output gets no such fact. Tests: the block of vcfr-roundtrip on the page of VG020 shows "60 in the input, 59 in the output". For every observation with an output, n equals record_count and m equals the number of record lines of the corpus file, counted in the test without the code of the site.

C3. README.md: the four counts in the line of links and in the alternative text of the picture follow the data. The reviewer expects 20 defects, 11 tools, 17 operations and 357 observations. Change nothing else in the README.

C4. docs/ROADMAP.md. Under "Tool observations" add the ticked item: Add the readers vcfR and scikit-allel, for 357 observations across seventeen operations and eleven tools. Under "Coverage and access" the item "Expand from nine configured tools to 12." becomes: Expand to 12 configured tools (11 of 12 configured).

PART D: results

D1. Push the branch and open the pull request against main, so that the hosted jobs run. The Linux tool job fails once at its comparison, because the results do not hold the new rows yet. That is expected. Download the artifact of that run and check it before you copy anything.
- observations.jsonl holds 357 rows. The 315 rows of the 15 present operations, taken out of the file in their order, are byte for byte the committed file, with the SHA-256 7a5d4d56b9be2d071a874ed600bbf08ce05271f29d53bfc0694e1976d27e358d. If not, stop and report.
- repairs.jsonl has the SHA-256 33ecddca699e370b5444461ce66f04c898a38716e6ef66f899cdb9978858e1d0. If not, stop and report.
- environment.json: harness_version stays 0.3.0.dev0, operations_sha256 changes and tool_versions gains two lines. If anything else differs, stop and report.
- conda-packages.txt: the line of every package that tools/environment.yml pinned before this task is unchanged. If not, stop and report. Report the diff.
- Compare the 42 new rows and the two version lines with facts 5, 6 and 7. Do not stop for a difference. The hosted run is the record. Report every difference in full.

D2. Copy the files of the artifact into results/ unchanged, with the new conda-packages-r.txt. Regenerate every generated document and picture. Commit and push. Every job must pass on the final commit.

D3. Tests for the results.
- test_recorded_repair_and_observation_versions pins the SHA-256 of the whole observations file. It now pins the rows of the 15 operations of release 0.2.0: taken out of the file in their order, their lines have the SHA-256 7a5d4d56b9be2d071a874ed600bbf08ce05271f29d53bfc0694e1976d27e358d.
- A new test: each of the two new operations has 21 rows, one for the clean base and one for each defect file.

PART E: records

E1. CHANGELOG.md, under "Unreleased", three entries:
- Added two readers to the table: vcfR with read.vcfR and write.vcf, and scikit-allel with read_vcf. The results hold 357 observations of 17 operations by 11 tools.
- An operation can name a second tool environment. vcfR runs in an environment of its own, because R cannot be installed next to the other pinned tools.
- The phone-size overview narrows its cells when more operations are shown. An observation with an output shows the number of records in the input and in the output.

E2. docs/DECISIONS.md, three new entries with exactly these titles and texts.
Title: Give R an environment of its own
Text: R cannot be installed into the environment of the other tools. On 2026-12-10 the solver reported that bcftools 1.25 needs gsl 2.6 and pysam 0.24.1 needs libdeflate 1.25, and it found no build of r-base 4.3, 4.4 or 4.5 that fits, because each needs gsl 2.7, libdeflate 1.27 or icu 73. So vcfR is pinned in tools/environment-r.yml. An operation names that environment with the field env, and the harness puts the bin folder of the environment first on PATH for that operation alone. The hosted job records the package list of the second environment as results/conda-packages-r.txt.
Title: Read with scikit-allel and write no VCF
Text: scikit-allel reads a VCF into arrays. The operation calls read_vcf with all fields and writes three lines about what came back: the number of variants, the sample names and the names of the arrays. These lines are a report of the script and not messages of scikit-allel. The operation writes no VCF, so its output class is none. The function write_vcf of scikit-allel is not used, because its documentation calls it preliminary and says that it does not support sample data (https://scikit-allel.readthedocs.io/en/stable/io.html#allel.write_vcf).
Title: Narrow the cells of the phone-size picture
Text: With 17 operations the phone-size picture no longer fits cells of 15 units. The cell width is now the largest whole number from 15 down to 12 that fits, and the column labels shrink with it. The reviewer looked at the result at a width of 390 px.

WHAT STAYS
Do not change the version or LATEST_RELEASE. Do not change examples/ or docs/releases. Do not change corpus/ or the catalogue. Do not change tools/repairs.toml. Do not change the 15 present entries of tools/operations.toml or the two present scripts. Do not change the wording of a report of the checker or the fixer. Add no interpretation of any result, in a page, a document or a test name.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks on the pull request and report each job. Every job must pass on the final commit. Do not merge the pull request.

REPORT
Use the report format from AGENTS.md. Add:
- the results of step 0
- for the artifact: the five checks of D1 with their results, the SHA-256 of each file, the numbers of the hosted runs that you used, and how long the observe step took
- the 42 new rows as a table with operation, file, status, output class, record_count, stderr_tail and report_head, and every difference from facts 5, 6 and 7
- the diff of conda-packages.txt and the number of lines of conda-packages-r.txt
- the list of files that D2 changed
- the cell width and the label size of the phone-size picture
- the file list of the built site with the runtime and with sizes
```
