```text
TASK 16b: commands that a shell can run, and small fixes from the review of Task 16

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-16b.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/, examples/, results/, tools/operations.toml or tools/repairs.toml. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

WHERE THIS WORK GOES
Pull request #14 is not merged. Do not merge it. Do not open a new pull request. Work on the branch task-16-repairs and push new commits to it. The head of the branch must be commit 509b757 when you start. If it is not, stop and report.

WHY
The review of Task 16 passed every check of the task. It also found one fault in what the reviewer asked for. The site shows a recorded argument with a space inside double quotes and escapes nothing. The reviewer pasted every repair into bash and into dash exactly as the pages show it, with the placeholders replaced by real paths. 30 of 42 runs gave the output of the recorded run. Five repairs stopped with an awk syntax error. The repair awk-drop-repeated-records exited zero and gave 1 record of 60, with no message. A reader will copy these commands, so the pages must show lines that a shell reads back as the recorded arguments. With the quoting of part A all 42 runs gave the output of the recorded run, in bash and in dash. The other parts are small faults that the same review found.

PART A: commands in shell quoting

A1. One function shows a recorded argument, for every place where the site shows steps: the operations page, the observation blocks and the repair blocks.
- An argument that is not empty and holds only ASCII letters, digits and the characters _ @ % + = : , . / - { } is shown as it is.
- Every other argument is shown inside single quotes. A single quote inside it is written as '\'' (quote, backslash, quote, quote). An empty argument is shown as ''.
- The arguments of a step are joined with one space. A redirect is shown as today, with " > " and the target under the same rule.
This is rule 19 for the output format "shell command line": the arguments stay as recorded, and only the quoting is added.

A2. Seven shown lines change. They must read exactly as below. No other shown command changes.
awk 'BEGIN { print "1 chr1"; print "2 chr2"; print "3 chr3"; print "X chrX"; print "MT chrM" }' > {workdir}/chr-names.txt
awk '!/^##contig=/' {input} > {workdir}/no-contigs.vcf
awk '{ sub(/\r$/, ""); print }' {input}
awk 'BEGIN { FS = OFS = "\t" } /^#/ { print; next } { $1 = ($1 == "MT") ? "chrM" : "chr" $1; print }' {input}
awk '/^#/ || !seen[$0]++' {input}
awk 'BEGIN { FS = OFS = "\t" } !/^#/ && $1 == "chr3" { $2 = $2 + 1 } { print }' {input}
awk 'BEGIN { FS = OFS = "\t" } !/^#/ { $4 = toupper($4); if ($5 !~ /[<>\[\]]/) $5 = toupper($5) } { print }' {input}

A3. Placeholders. Add one paragraph in two places. Show each placeholder in code style.
- In the section Repairs of every defect page that has at least one repair block, directly after the paragraph "Each command below is a command of another tool. It was run on this file and on the clean base with the pinned tools.": The commands are written for a POSIX shell. A name in braces is a placeholder: {input} is the VCF file, {reference} is the reference FASTA and {workdir} is the working folder, where the harness also puts the support files of the corpus.
- On the operations page, directly under the heading "Operations": The commands are written for a POSIX shell. A name in braces is a placeholder: {input} is the VCF file, {reference} is the reference FASTA, {workdir} is the working folder, where the harness also puts the support files of the corpus, and {tools} is the folder tools of the repository.

A4. AGENTS.md: add rule 22, word for word: Recorded commands are shown as lines that a POSIX shell reads back as the recorded arguments. A test checks every shown command.

A5. Tests.
- For every operation and every repair, read each command line from the built pages (the operations page, the observation blocks of one defect page and every repair block), undo the HTML escaping, split it with shlex.split in POSIX mode and find the recorded arguments of that step, followed by ">" and the target when the step has a redirect. The test takes the recorded arguments from the TOML files, not from the function of A1.
- The function of A1 gives these lines for these arguments: plain gives plain. {input} gives {input}. An empty argument gives ''. "a b" gives 'a b'. it's gives 'it'\''s'. $HOME gives '$HOME'. a"b gives 'a"b'. back\slash gives 'back\slash'. *.vcf gives '*.vcf'. !x gives '!x'. ~/x gives '~/x'. a;b gives 'a;b'. An argument with the letter e with an acute accent (U+00E9) is shown inside single quotes.
- The seven lines of A2 are found on the pages, each as one line of a command block.

PART B: the table of repairs

B1. repairs.html and docs/REPAIRS.md: sort the rows by defect ID. Rows of one defect keep the order of tools/repairs.toml. The first five rows are VG001, VG002, VG003, VG003, VG004. The last row is VG020 with "Add the final line feed".
B2. In both, the fifth column header reads "On the defect file". The blocks on the defect pages keep "On this file".
B3. A result reads "Output equals the clean base, byte for byte" only when the status is exit0 too. A run with another status shows the status badge, whatever its output. A test covers a row with identical output and a non-zero exit.
B4. Commit the new docs/REPAIRS.md. It must equal a fresh render.

PART C: the usage guide, both editions

C1. The paragraph that starts with "The record comparison values are" belongs to the observation fields. Put it back directly under the table of the observation fields, before the heading "Repair fields".
C2. In the paragraph that starts with "The output is plain text", replace the last sentence with these two: While it works, the fixer needs free space in the folder of the output, about three times the size of the unpacked VCF. If the fixer is killed, a hidden folder whose name starts with .vcf-gauntlet- can stay in that folder, and you can delete it.
The reviewer measured the space on real small file systems after the change of Task 16: 2.0 times for a file with CR LF line ends, 2.6 times when the records are sorted, and 3.0 times in a folder without hard links with a plain output.

PART D: the fixer when something goes wrong

D1. A read-only file system. When the working folder cannot be created because the file system is read-only (errno EROFS), the command ends with status 2 and the line of Task 16: "The folder of the output file cannot be written." Today it prints a raw "[Errno 30]" line. A test raises OSError with EROFS at the creation of the working folder and finds the line.

D2. A full disk. When any step of the fix command fails with errno ENOSPC or EDQUOT, the command ends with status 2 and this line: There is not enough free disk space. The fixer needs about three times the size of the unpacked VCF in the folder of the output file.
Nothing stays in the folder of the output. Today it prints a raw "[Errno 28]" line. A test makes a write of a round raise OSError with ENOSPC and finds the line, status 2 and a folder with no new entry.

D3. Stop signals, for the commands check and fix. The reviewer sent real signals to the fix command in the middle of a file of 1,000,000 records. After SIGTERM and after SIGHUP the hidden working folder stayed, with 58 to 68 MB. After Ctrl-C the folder was removed, and a Python traceback was printed.
- On SIGTERM and on SIGHUP the command removes its working files, prints the line "vcf-gauntlet: Stopped before the end." on stderr and ends with status 128 plus the number of the signal, so 143 and 129.
- On Ctrl-C it does the same with status 130 and prints no traceback.
- Install a handler only for a signal that the platform has. On Windows SIGHUP does not exist.
- One way that the reviewer tested: the handler raises an exception that derives from BaseException, the context managers remove the working files, and main prints the line and returns the status.
Tests, all in process: the handlers are installed when check or fix runs. A KeyboardInterrupt raised inside a round of the fixer gives status 130, the line, no traceback, and a folder with no new entry. The stop exception of SIGTERM raised at the same place gives status 143, the line and a folder with no new entry. The reviewer tests the real signals.

PART E: records

E1. CHANGELOG.md under "Unreleased": one line for the shell quoting of shown commands, one for the stop signals and the two messages.
E2. All earlier tests still hold. Change a test of an earlier task only where this task changes the text that it checks.
E3. The site still has 58 files. Two builds are byte-identical. results/ is unchanged, so the hosted tool job must pass without a new artifact.

BEFORE YOU FINISH
Run the five local checks. Push to task-16-repairs. Wait for the hosted checks on pull request #14 and report each job. Do not merge.

REPORT
Use the report format from AGENTS.md. Add the seven lines of A2 as the built pages show them, the first five and the last row of the table of B1, the paragraph of C2 as the Markdown edition shows it, the list of the site files that differ from the build of commit 509b757, and the test names of part D.
```
