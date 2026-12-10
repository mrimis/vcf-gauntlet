```text
TASK 16: recorded repairs with other tools, and four fixes to the fixer

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-16.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/ or examples/. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

STEP 0: close Task 15
1. Read the hosted checks on pull request #13. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the checks and the Website workflow on main. Then fetch https://mrimis.github.io/vcf-gauntlet/index.html. It must return HTTP 200 and hold the text "vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz". Report what you find.
3. Make your local main match origin/main. Create the branch task-16-repairs from it.

WHY
The fixer repairs 11 of the 20 defects and leaves the others, because their repair changes a position, an allele or a genotype. For those a reader needs a command of another tool. This task records such commands the way the project records everything else: each one is run in the hosted workflow with the pinned tools, on the defect file and on the clean base, and the result is kept. A repair is a command, or a short chain of commands, that was run on a defect file and gave back the clean base. A result for one file makes no promise for another file. The reviewer wrote the repairs and the reader texts below, and ran every repair with the pinned tools. Use the texts word for word.

PART A: the repairs file

A1. tools/environment.yml: add the line "  - gawk=5.4.2" at the end of the dependencies. Change nothing else. The reviewer solved the environment with and without this line. Five packages are added (gawk, gmp, libasprintf, libgettextpo, mpfr) and no other package changes.

A2. Create tools/repairs.toml with exactly the content between the two marker lines below. The marker lines are not part of the file.
----- BEGIN tools/repairs.toml -----
[[repair]]
id = "bcftools-rename-chrs"
title = "Rename the contigs with bcftools annotate"
defects = ["VG001"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [
  { args = ["awk", 'BEGIN { print "1 chr1"; print "2 chr2"; print "3 chr3"; print "X chrX"; print "MT chrM" }'], stdout = "{workdir}/chr-names.txt" },
  { args = ["bcftools", "annotate", "--rename-chrs", "{workdir}/chr-names.txt", "{input}"] },
]
output = "stdout"

[[repair]]
id = "bcftools-reheader-fai"
title = "Rewrite the contig lines from the reference index"
defects = ["VG002", "VG010"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "reheader", "--fai", "{reference}.fai", "{input}"] }]
output = "stdout"

[[repair]]
id = "bcftools-reheader-fai-sort"
title = "Rebuild the contig lines in reference order, then sort"
defects = ["VG003"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [
  { args = ["awk", '!/^##contig=/', "{input}"], stdout = "{workdir}/no-contigs.vcf" },
  { args = ["bcftools", "reheader", "--fai", "{reference}.fai", "{workdir}/no-contigs.vcf"], stdout = "{workdir}/reheadered.vcf" },
  { args = ["bcftools", "sort", "{workdir}/reheadered.vcf"] },
]
output = "stdout"
drop_lines = ['^Writing to ']

[[repair]]
id = "gatk-update-dictionary-sortvcf"
title = "Replace the sequence dictionary, then sort with GATK"
defects = ["VG003"]
tool = "gatk"
version_command = ["gatk", "--version"]
version_pattern = "Genome Analysis Toolkit"
steps = [
  { args = ["gatk", "UpdateVCFSequenceDictionary", "-V", "{input}", "--source-dictionary", "{workdir}/reference.dict", "--replace", "true", "--output", "{workdir}/dictionary.vcf"] },
  { args = ["gatk", "SortVcf", "-I", "{workdir}/dictionary.vcf", "-O", "{workdir}/out.vcf", "--CREATE_INDEX", "false"] },
]
output = "file"
output_file = "{workdir}/out.vcf"
keep_lines = ["USER ERROR", "Exception", "AssertionError", " WARN "]
substitutions = [['^\d\d:\d\d:\d\d\.\d+ ', ""]]
warning_pattern = " WARN "

[[repair]]
id = "bcftools-sort"
title = "Sort the records"
defects = ["VG004", "VG012"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "sort", "{input}"] }]
output = "stdout"
drop_lines = ['^Writing to ']

[[repair]]
id = "bcftools-norm-check-ref-s"
title = "Set or swap REF to match the reference"
defects = ["VG005", "VG006"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "norm", "-c", "s", "-f", "{reference}", "{input}"] }]
output = "stdout"

[[repair]]
id = "bcftools-norm"
title = "Left-align and trim with the reference"
defects = ["VG007", "VG018"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "norm", "-f", "{reference}", "{input}"] }]
output = "stdout"

[[repair]]
id = "bcftools-view"
title = "Rewrite the file with bcftools view"
defects = ["VG008", "VG020"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "view", "{input}"] }]
output = "stdout"

[[repair]]
id = "awk-strip-cr"
title = "Remove the carriage returns"
defects = ["VG008"]
tool = "awk"
version_command = ["awk", "--version"]
steps = [{ args = ["awk", '{ sub(/\r$/, ""); print }', "{input}"] }]
output = "stdout"

[[repair]]
id = "awk-chrom-add-chr"
title = "Add the chr prefix to CHROM"
defects = ["VG009"]
tool = "awk"
version_command = ["awk", "--version"]
steps = [{ args = ["awk", 'BEGIN { FS = OFS = "\t" } /^#/ { print; next } { $1 = ($1 == "MT") ? "chrM" : "chr" $1; print }', "{input}"] }]
output = "stdout"

[[repair]]
id = "bcftools-norm-rm-dup-exact"
title = "Remove exact duplicate records"
defects = ["VG013"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "norm", "-d", "exact", "{input}"] }]
output = "stdout"

[[repair]]
id = "awk-drop-repeated-records"
title = "Drop repeated record lines"
defects = ["VG013"]
tool = "awk"
version_command = ["awk", "--version"]
steps = [{ args = ["awk", '/^#/ || !seen[$0]++', "{input}"] }]
output = "stdout"

[[repair]]
id = "bcftools-fixref-flip"
title = "Flip the strand with the fixref plugin, then drop its tag"
defects = ["VG014"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [
  { args = ["bcftools", "+fixref", "{input}", "--", "-f", "{reference}", "-m", "flip"], stdout = "{workdir}/fixref.vcf" },
  { args = ["bcftools", "annotate", "-x", "INFO/FIXREF", "{workdir}/fixref.vcf"] },
]
output = "stdout"

[[repair]]
id = "awk-shift-pos-chr3"
title = "Add one to POS on chr3"
defects = ["VG015"]
tool = "awk"
version_command = ["awk", "--version"]
steps = [{ args = ["awk", 'BEGIN { FS = OFS = "\t" } !/^#/ && $1 == "chr3" { $2 = $2 + 1 } { print }', "{input}"] }]
output = "stdout"

[[repair]]
id = "bcftools-norm-join"
title = "Join the split records"
defects = ["VG016", "VG017"]
tool = "bcftools"
version_command = ["bcftools", "--version"]
steps = [{ args = ["bcftools", "norm", "-m", "+any", "{input}"] }]
output = "stdout"

[[repair]]
id = "vcftools-recode"
title = "Rewrite the file with vcftools"
defects = ["VG019"]
tool = "vcftools"
version_command = ["vcftools", "--version"]
steps = [{ args = ["vcftools", "--vcf", "{input}", "--recode", "--recode-INFO-all", "--stdout"] }]
output = "stdout"
drop_lines = ['^Run Time = ']

[[repair]]
id = "awk-uppercase-alleles"
title = "Write REF and ALT in upper case"
defects = ["VG019"]
tool = "awk"
version_command = ["awk", "--version"]
steps = [{ args = ["awk", 'BEGIN { FS = OFS = "\t" } !/^#/ { $4 = toupper($4); if ($5 !~ /[<>\[\]]/) $5 = toupper($5) } { print }', "{input}"] }]
output = "stdout"

[[repair]]
id = "awk-final-newline"
title = "Add the final line feed"
defects = ["VG020"]
tool = "awk"
version_command = ["awk", "--version"]
steps = [{ args = ["awk", "1", "{input}"] }]
output = "stdout"
----- END tools/repairs.toml -----

A3. A repairs file uses the grammar of tools/operations.toml, with tables named [[repair]] and two more required keys: title, one line of text, and defects, a non-empty list of defect IDs. Reject an unknown key, a duplicate id, an unknown defect ID and a defect that the catalogue marks as not repairable.

PART B: the run

B1. "vcf-gauntlet observe" gains "--repairs FILE". With it, after the operations, the harness runs every repair twice on the clean base and twice on each defect file that the repair lists. A repair runs the way an operation runs: the same work folder, support files, placeholders, time limit and treatment of stderr lines. The two runs must agree in every field, as for observations.

B2. The command writes repairs.jsonl next to observations.jsonl. It holds one JSON object per line, sorted by repair ID and then by file, with these fields in this order: repair, title, tool, tool_version, file, defect_id, input_sha256, steps, status, exit_code, failed_step, output_detail, equals_base, stderr_tail.
- file, defect_id, input_sha256, steps, status, exit_code, failed_step, tool_version and stderr_tail mean what they mean in an observation.
- output_detail is null when the run gave no output. Otherwise it holds record_count, records_vs_base (identical, equivalent or different, by the existing comparison), contigs_vs_base (true or false, by the existing comparison), final_newline (true when the output ends with a line feed) and identical_to_base (true when the output is the clean base byte for byte).
- equals_base is true when all of these hold: the status is exit0, there is an output, records_vs_base is identical or equivalent, contigs_vs_base is true and final_newline is true. Otherwise it is false.

B3. environment.json gains two keys: repairs_sha256, and repair_tool_versions, which lists the version line of every tool of the repairs in the form of tool_versions. tool_versions itself stays as it is, so the line "Recorded with:" of the check report does not change. Without --repairs the command writes exactly what it writes today.

B4. --check also compares repairs.jsonl. --require-clean-exit0 also stops the run when a repair does not exit zero on the clean base.

PART C: the hosted run and the results

C1. The hosted tool job passes --repairs tools/repairs.toml. It uploads repairs.jsonl in its artifact and compares it with results/repairs.jsonl.

C2. Rule 20 holds. Push the branch. The first hosted run cannot pass, because results/repairs.jsonl does not exist yet and environment.json changes. That is expected once. Download the artifact of that run. Its observations.jsonl must be the committed one byte for byte, with SHA-256 7a5d4d56b9be2d071a874ed600bbf08ce05271f29d53bfc0694e1976d27e358d. If it is not, stop and report. Copy repairs.jsonl, environment.json and conda-packages.txt from the artifact into results/ unchanged, commit and push. Every job must pass on the final commit.

C3. Expected results. The reviewer ran every repair with the pinned tools, once with a runner of its own and once through the harness of this project, and again today.
- There are 42 rows: 18 on the clean base and 24 on defect files. Every row has the status exit0.
- equals_base is true on all 24 defect rows.
- On the clean base equals_base is true for 16 repairs. It is false for awk-chrom-add-chr and for awk-shift-pos-chr3, with records_vs_base different.
- records_vs_base is equivalent for bcftools-norm-check-ref-s on VG005. It is identical on every other row where equals_base is true.
- identical_to_base is true on 14 rows. On defect files: bcftools-reheader-fai on VG010, awk-strip-cr on VG008, awk-chrom-add-chr on VG009, awk-drop-repeated-records on VG013, awk-shift-pos-chr3 on VG015, vcftools-recode on VG019, awk-uppercase-alleles on VG019 and awk-final-newline on VG020. On the clean base: bcftools-reheader-fai, awk-strip-cr, awk-drop-repeated-records, vcftools-recode, awk-uppercase-alleles and awk-final-newline.
- The awk version line starts with "GNU Awk 5.4.2".
If the hosted run differs in any of these points, stop and report. Do not change a repair to make it pass.

C4. The wheel carries results/repairs.jsonl, by the same force-include mechanism as observations.jsonl. An editable checkout reads it from results/.

PART D: what readers get

D1. Each defect page gets a section "Repairs" with the id repairs, directly after "What the fixer does". Its content, in this order:
- Only for the eleven defects that the fixer repairs, this paragraph, word for word, and after it a code block with the command "vcf-gauntlet fix {file name of the defect file} --out fixed.vcf --reference reference.fa": The fixer of vcf-gauntlet gives back the clean base from this file, byte for byte. A test of the project checks that on every change.
- For a defect with at least one recorded repair, this sentence, word for word: Each command below is a command of another tool. It was run on this file and on the clean base with the pinned tools.
- Then one block for each repair that lists the defect, in the order of tools/repairs.toml. A block has the id "repair-" followed by the repair ID. It shows the title, the steps as recorded (rule 19) in the style of the observation blocks, the tool and its version, and two result lines, "On this file" and "On the clean base". A result reads "Output equals the clean base, byte for byte" when identical_to_base is true. It reads "Output equals the clean base" when only equals_base is true. It reads "Output differs from the clean base" when the run exited zero and equals_base is false. Otherwise it shows the status badge of the observation blocks. Then come the retained stderr lines of the run on this file, if there are any.
- A defect without a recorded repair shows this sentence in place of the blocks: No repair with another tool is recorded for this defect.

D2. The defect summary on the front page gets a last column "Repairs". It holds the number of recorded repairs with equals_base true on that file, linked to the Repairs section of the defect page. A zero is not linked. The sentence above the table gets one more sentence at its end: The last column counts the recorded repairs with other tools. The glossary of the front page gets one more entry, after "Defect". Term: Repair. Text: A command of another tool that was run on a test file and gave back the clean base.

D3. A new page repairs.html with the heading "Repairs with other tools". Its opening sentences, word for word: "A repair is a command of another tool that was run on a defect file and gave back the clean base. Each line below is one such run with the pinned tools. A result for one file makes no promise for another file. The fixer of vcf-gauntlet is not in this table. It has its own section on the front page." The words "its own section" link to index.html#fix. Then one table with one row for each repair and defect that the repair lists: the defect ID and title, the repair title linked to its block on the defect page, the tool, the result on the defect file and the result on the clean base, in the words of D1. The table follows the small-screen rules of the other tables. The menu keeps its five links.

D4. Front page, section fix. Directly before the link "What the fixer does for each defect", add this sentence and, after it, the link "Repairs with other tools" to repairs.html: For {with} of the {left} defects that the fixer leaves, the list of repairs holds a command of another tool that was run on the test file and gave back the clean file. The page takes both numbers from the data: {left} is the number of defects without a fix of the fixer, and {with} is the number of those that have a recorded repair with equals_base true. Today they are 8 and 9.

D5. "vcf-gauntlet repairs --in DIR --out FILE" writes docs/REPAIRS.md: the heading and the opening sentences of D3, with the link to the front page section, and the same table in Markdown. Commit the file.

D6. README.md, section "Fix what can be fixed". After the sentence "After a fix it reads its output back and compares it with the input, record by record.", add the sentence of D4 with the numbers 8 and 9 and with the link "Repairs with other tools" to docs/REPAIRS.md. A test compares the two numbers with the data. The link "Usage guide" stays last.

D7. Usage guide, both editions.
- Section "Fix what can be fixed": directly before the line "What the fixer does for each defect:", add the sentence of D4 with the link "Repairs with other tools". It goes to repairs.html in the site edition and to REPAIRS.md in the Markdown edition.
- At the end of the paragraph that starts with "The output is plain text", add this sentence: While it works, the fixer needs free space in the folder of the output, about four times the size of the unpacked VCF.
- The site publishes data/repairs.jsonl. The section "Read the published observations" lists it with one sentence and with the meaning of every field, also of repairs_sha256 and repair_tool_versions.

D8. Reports.
- Check report: in every block of FOUND, directly after the line "Fix:", a new line. With recorded repairs that have equals_base true on the test file of this defect: "  Repairs recorded for the test file: {title} ({tool})", with the repairs in the order of tools/repairs.toml and "; " between them. Without one: "  Repairs recorded for the test file: none".
- Fix report: the same line in every block of NOT FIXED, directly before its line "More:".
- JSON: every object of defects in the check report gets one more key at its end, repairs: a list of objects with the keys id, title and tool, empty when there is none. Every object of not_fixed in the fix report gets the same key at its end.
- For the VG015 file the line reads: "  Repairs recorded for the test file: Add one to POS on chr3 (awk)". For VG011 it reads: "  Repairs recorded for the test file: none".

D9. docs/METHOD.md gets a section "Repairs with other tools", after "The fixer", with these sentences, word for word: "A repair is a command of another tool, or a short chain of commands. It is run twice on the clean base and twice on each defect file that it lists. Its output equals the clean base when the command exits zero, the records are identical or equivalent to those of the clean base, the contig lines are identical and the output ends with a line feed. The check does not compare the other header lines. A result for one file makes no promise for another file. The fixer of vcf-gauntlet is not recorded this way. Tests check it on every change." Update "Reproducing the results" for --repairs.

D10. CHANGELOG.md under "Unreleased". docs/ROADMAP.md: tick "Compare repaired outputs with the clean answer key." CONTRIBUTING.md: say in a few sentences how to add a repair.

PART E: tests

E1. Parser. It accepts the committed file and finds 18 repairs. It rejects an unknown key, a duplicate id, an empty defects list, an unknown defect ID and VG011, which the catalogue marks as not repairable.

E2. Harness, with stand-in commands as in the existing harness tests. equals_base is true for identical records and for equivalent records. It is false for different records, for different contig lines, for an output without a final line feed, for a non-zero exit and for no output. identical_to_base is true only for an output that is the clean base byte for byte. A difference between the two runs stops the run. --check fails when repairs.jsonl differs. Without --repairs the outputs are those of today.

E3. Committed results. results/repairs.jsonl has one row for each repair on the clean base and one for each repair on each defect that it lists, and no other row. Titles, tools and steps equal those of tools/repairs.toml. equals_base equals a value that the test computes with its own code from the other fields. Every repairable defect has at least one row with equals_base true. VG011 has no row. repairs_sha256 in results/environment.json is the SHA-256 of tools/repairs.toml. tool_versions in results/environment.json is what it was before this task.

E4. Site and documents. Each defect page lists exactly its repairs, and each result reads what the test derives from the data with its own code. Steps are shown as recorded. The eleven defects of the fixer, and no other, show the fixer paragraph and its command. The Repairs column of the summary equals a count that the test computes with its own code. repairs.html has one row for each repair and defect, and every link and anchor resolves. docs/REPAIRS.md equals a fresh render. data/repairs.jsonl equals results/repairs.jsonl. Two builds are byte-identical. All earlier site tests still hold.

E5. Reports. For each defect file of the corpus, the line of D8 in the check report equals a line that the test builds with its own code from results/repairs.jsonl. The fix report of the VG015 file holds the line directly before "More:". The JSON keys of D8 are present and last. The reports in the usage guide and on the front page equal fresh runs. The wheel job still passes: the installed wheel prints the same reports as the checkout.

E6. All earlier tests still hold. Change a test of an earlier task only where this task changes the text that it checks.

PART F: four fixes from the review of Task 15

F1. A folder without hard links. The fixer publishes OUT with a hard link. On a file system without hard links, such as exFAT or FAT, the command ends today with status 2 and a raw system message, and writes nothing. Change it. When the hard link fails for any reason other than an existing OUT, create OUT with exclusive creation, copy the bytes into it, and compare OUT with the last file as before. If OUT exists already, the line is the one of today. If the copy or the comparison fails, remove OUT. A test makes os.link raise OSError and finds OUT written, correct and verified. A second test does the same with an OUT that appears in the meantime and finds status 2 and that file untouched.

F2. The number after "Done:" for VG008. When a round removes a bare CR from the end of the last line together with the CR LF line ends, that line now ends with a line feed alone too. Count it. Example: apply the injector of VG008 and then the injector of VG020 to the clean base. Today the report says "Found: 69 (lines)" and "Done: 69 lines now end with a line feed alone." It must say "Found: 69 (lines)" and "Done: 70 lines now end with a line feed alone." Keep the single rewrite.

F3. Working space. For a file of 1,000,000 records with 47 MB of text the working files reach 167 MB when the records are sorted. Remove each working file as soon as no later step needs it: the unpacked copy of FILE, the file of an earlier round and the tables of a finished round. Report the largest total size of the working files, before and after this change, for the two generated files of the Task 15 report.

F4. A folder that cannot be written. When the working folder cannot be created in the folder of OUT, the command ends today with a raw "[Errno 13]" line. It must end with status 2 and the line "The folder of the output file cannot be written." A test makes the creation of the working folder raise PermissionError and finds that line.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the result of step 0. Add the 42 rows as a table with repair, file, status, records_vs_base, equals_base and identical_to_base. Add the awk version line, the SHA-256 of observations.jsonl in the artifact, the numbers of the hosted runs that you used, the packages that are new in conda-packages.txt, the numbers of F3, the check report of the VG015 file and the file list of the built site with sizes.
```
