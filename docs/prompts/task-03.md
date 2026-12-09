```text
TASK 3: the harness, five real tools and the first results table

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-03.md, inside one fenced text block.

STEP 0: close Task 2
1. Read the hosted checks on pull request #2. If all six passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job failed, stop and report.
2. Make your local main match origin/main. Create the branch task-03-harness from it.

PART A: two changes first
A1. Add the header line ##reference=reference.fa to the clean base, directly after the ##fileformat line. Rebuild. Every defect file inherits it. Update the tests that assume the old header. Reason: in the reviewer's run, vcf_validator 0.10.2 called the clean base valid but warned that no reference entry was listed. With this line the warning went away. Log this in docs/DECISIONS.md as a reviewer observation that the results of this task must confirm.
A2. Add a rule to AGENTS.md: a task branch may hold several commits. Never force-push. Pull requests are squash-merged.

PART B: the harness
B1. Operations file. tools/operations.toml defines each operation: id, tool, version_command, steps, output, and optional report_glob, drop_lines and warning_pattern.
  - A step is an argument list, run without a shell. Placeholders: {input}, {reference}, {workdir}. A step may name a file that receives its stdout.
  - output is "stdout" when the last step writes a VCF to stdout. Otherwise it is "none".
  - warning_pattern defaults to (?i)warning|\[W::
B2. Running. For each operation and each corpus VCF (the clean base and every defect file), make a fresh work directory. Copy the file to {workdir}/input.vcf, and the reference and its index to {workdir}/reference.fa and {workdir}/reference.fa.fai. Run the steps in order with a 60 second limit per step. Make the limit configurable for tests. Stop at the first step that fails.
B3. The observation. One JSON object per operation and file, with these fields: operation, tool, tool_version, file, defect_id, input_sha256, steps, status, exit_code, failed_step, output, output_detail, warned, stderr_tail, report_head.
  - tool_version: the first non-empty line that the version command prints, stdout and stderr combined.
  - steps: as written in the operations file, with placeholders.
  - status: "exit0", "nonzero", "signal" or "timeout".
  - output: only when status is exit0 and the operation writes a VCF, one of "equals_input", "equals_base" or "differs". Otherwise "none". Test equals_input first.
  - Two files are equal here when their records are equal and their ##contig lines are equal in ID, length and order. Compare records field by field. Treat the two alleles of an unphased GT as an unordered pair. Split lines on LF only, so a CR stays part of the last field and a CRLF file differs from the clean base.
  - output_detail: record count, records versus input, records versus base ("identical", "equivalent" or "different"), contig lines versus input and versus base.
  - warned: true when a kept stderr line or report line matches the operation's warning_pattern.
  - stderr_tail: the last three kept stderr lines. report_head: the first three lines of the files that report_glob matches.
  - Normalise text before storing it. Replace the work directory path with {workdir}. Drop lines that match the operation's drop_lines patterns.
B4. Put the comparison code in the package, in src/vcf_gauntlet/compare.py. Keep tests/compare_vcf.py separate and independent.
B5. Self-check. Run every operation twice per file. If the two observations differ, fail and name the operation. Fix that with drop_lines, never by hiding real output.
B6. Commands.
  - "vcf-gauntlet observe --operations FILE --corpus DIR --out DIR" writes observations.jsonl, sorted by operation and file, and environment.json.
  - With "--check DIR" it compares the fresh observations with a committed results directory and fails on any difference.
  - "vcf-gauntlet results --in DIR --out FILE" writes the Markdown table. Rows are the clean base and each defect. Columns are the operations. Cell text: "same as input", "clean base", "differs", "ok", "exit N", "signal N" or "timeout". Add " (w)" when warned is true. Put a legend and the tool versions under the table.
B7. Tests. Test the harness with fake tools only: small Python scripts run with the current interpreter. Cover exit0 with each output class, nonzero, timeout, death by signal (skip that one on Windows), a two-step operation, a report file, drop_lines, the self-check failing on volatile output, and --check failing on a changed observation. These tests must pass on all three operating systems with no bioinformatics tool installed.

PART C: five real tools
C1. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.
C2. tools/environment.yml: channels conda-forge and bioconda, with these exact versions: bcftools 1.25, htslib 1.25, vcftools 0.1.17, vcf-validator 0.10.2. The reviewer ran every command below with these versions on Linux.
C3. Seven operations.
  - bcftools-view: bcftools view {input}. Output stdout.
  - bcftools-norm: bcftools norm -f {reference} {input}. Output stdout.
  - bcftools-sort: bcftools sort {input}. Output stdout.
  - htslib-bgzip-tabix: bgzip -c {input} with stdout to {workdir}/input.vcf.gz, then tabix -p vcf {workdir}/input.vcf.gz. No output.
  - vcftools-recode: vcftools --vcf {input} --recode --recode-INFO-all --stdout. Output stdout.
  - ebi-vcf-validator: vcf_validator -i {input} -r text -o {workdir}/report. No output. Reports in {workdir}/report.
  - ebi-assembly-checker: vcf_assembly_checker -i {input} -f {reference} -r text -o {workdir}/report. No output. Reports in {workdir}/report.
  Mind one trap. The EBI programs are vcf_validator and vcf_assembly_checker, with underscores. The same environment holds a VCFtools script named vcf-validator, with a hyphen. Do not use that one.
  The reviewer saw three volatile lines. bcftools sort prints "Writing to" with a random temp path. vcftools prints "Run Time". The EBI tools print "Text report written to" with a numbered file name.
C4. Hosted job. Add a job on ubuntu-latest that creates the environment with mamba-org/setup-micromamba, installs this package, runs "vcf-gauntlet observe" into a fresh directory, uploads that directory as an artifact in every case, and then runs the --check against the committed results/ directory. Read each action's newest major tag from its repository.
C5. Bootstrap. On the first push there are no committed results, so the check fails. Download the artifact with the GitHub CLI, commit it as results/, write docs/RESULTS.md from it and push again. The job must then pass.
C6. Acceptance. All seven operations must end with status exit0 on the clean base. If one does not, stop and report it. Do not change an operation to make it pass.
C7. environment.json records the harness version, the sha256 of the operations file and each tool's version line. The hosted job also saves the full package list from micromamba as results/conda-packages.txt. The --check ignores that file.

PART D: documents
D1. docs/RESULTS.md is generated. A test fails when it is stale against results/.
D2. docs/METHOD.md: define status, output and warned exactly as above. State that a cell is an observation of one command on one file with one tool version. It is not a verdict on the tool.
D3. README: link the results table and add three sentences on how to reproduce it. Update docs/ROADMAP.md and CHANGELOG.md.
D4. Add no interpretation of any result anywhere. Put what you notice under "Questions or risks" in your report.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks, including the new job, and report each job. Open a pull request against main.

REPORT
Use the report format from AGENTS.md. Add the results table as text, and the list of drop_lines patterns you needed with the line each one removes.
```
