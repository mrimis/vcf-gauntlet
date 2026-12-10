```text
TASK 13: the front page in plain language, and the picture on small screens

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-13.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/, results/ or examples/.

STEP 0: close Task 12
1. Read the hosted checks on pull request #10. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the checks and the Website workflow on main. Then fetch https://mrimis.github.io/vcf-gauntlet/messages.html. It must return HTTP 200. Report what you find.
3. Make your local main match origin/main. Create the branch task-13-plain-overview from it.

WHY
The owner read the front page and could not tell what the project is, why it exists, whom it helps or whether it is a program. The front page must answer these four questions for a researcher who does not write code. The reviewer wrote the text below. Use it word for word, and add no sentence of your own to these sections. A name in braces is a value that the page takes from the data when it is built. Never type such a value. If a sentence below is wrong for the data, stop and report.

PART A: the front page

A1. Order of the page. The heading and the lead. The entry links. The counts. Then these sections, each with the id in brackets:
- The problem (problem)
- What vcf-gauntlet is (what)
- Three examples from the record (examples)
- What you can do with it (uses)
- Is this a program? (program)
- How to read the results (reading)
- the existing Defect summary and Results by tool with the existing legend, unchanged
- Words used on this site (words)

A2. Heading and descriptions.
Heading (h1) and page title:
Small VCF files with known defects, and what real tools do with them
Meta description and og:description:
Small VCF test files with one known defect each, and a record of what widely used tools did with them.

A3. Lead, directly under the heading:
A VCF file lists the genetic variants found in a group of samples. On its way from the sequencer to a result, the file passes through many programs. vcf-gauntlet is a set of small test files, each with one known defect, together with a record of what widely used tools did with each one.

A4. Entry links, in this order. "Skip to the results" goes to the defect summary. "Words used on this site" goes to that section. "Source on GitHub" and "How to cite" stay as they are. The links to the usage guide and to the message index move into the section "What you can do with it".

A5. Section "The problem". Three paragraphs:
Two VCF files can both look fine and still differ in small ways. One names a chromosome 1 and the other names it chr1. One counts positions from zero. One was saved by a Windows program.
When such a file reaches the next program, the program may stop with an error. It may repair the file. Or it may finish and pass the problem on.
The last case is the hardest to notice, because the run looks like a success. Files change hands often: from a sequencing centre to a lab, between two cohorts that are merged, or on the way to a collaborator.

A6. Section "What vcf-gauntlet is". One paragraph:
vcf-gauntlet works like a set of control samples. In the lab, an assay is first run on samples with a known answer. These files are samples with a known answer for software that reads VCF.
Then a list of three items:
One clean file. It is a small, made-up VCF with {records} variant records for {samples} samples. It holds no human data.
{defects} defect files. Each is the clean file with one deliberate change, such as a record written twice, positions that are off by one or chromosome names without chr.
A record of {observations} runs. {operations} commands from {tools} tools were run on every file. Each run records whether the command stopped with an error and whether its output still matched the file it was given or the clean file. The tools are {tool names}.
Then one paragraph:
Each result describes one command on one file with one version of a tool. It is an observation and not a verdict on the tool.
Count {records} and {samples} in corpus/base.vcf. {tool names} are the tool names as recorded, in the order of the picture, separated by commas, with "and" before the last.

A7. Section "Three examples from the record". First line:
Each example is one defect file. The numbers count the {operations} commands that were run on it.
Then three blocks in this order: VG001, VG015, VG008. Each block holds, in this order:
a. A heading with the ID and the catalogue title, linked to the defect page.
b. The reviewer's sentences for that defect, given below.
c. Five lines with the number of operations in each of the five groups of the picture for that file, in the order of the picture, under these labels: "Stopped with an error", "Finished, same as the file it was given", "Finished, same as the clean file", "Finished, other output", "Finished, no VCF written".
d. For VG001 and VG015 only: the words "One recorded message, from", then the operation ID bcftools-norm linked to its block on the defect page, then the first retained stderr line of that observation, shown as recorded (rule 19).
Sentences for VG001:
The file names its chromosomes 1, 2 and X. The reference genome names them chr1, chr2 and chrX. Both ways of naming are in common use.
Sentences for VG015:
Every variant on one chromosome is written one position too early. This can happen when positions are copied from a format that counts from zero.
Sentences for VG008:
The file was saved by a program that ends lines the Windows way. Every line carries one extra character that cannot be seen.
With today's results the reviewer counts, in label order: VG001 5, 6, 0, 1, 3. VG015 3, 8, 0, 1, 3. VG008 0, 0, 9, 1, 5. The two messages are
[E::faidx_adjust_position] The sequence "1" was not found
Reference allele mismatch at chr3:491 .. REF_SEQ:'G' vs VCF:'A'
If your page shows anything else, stop and report.

A8. Section "What you can do with it". Four items. Each has a title, one paragraph and one link.
Title: You got an error message
Text: Open the message index and search the page for a few words of your message. Each entry links to the files and commands that printed it.
Link: "Find by message", to messages.html
Title: You want to understand one defect
Text: Pick a defect in the summary below. Its page shows the changed lines next to the clean ones and what every command did with the file.
Link: "Defect summary", to that section
Title: You pass files to other people
Text: Read the list of defects as a checklist before a file goes to a collaborator, a core facility or an analysis service.
Link: "Defect summary", to that section
Title: You write or run a pipeline
Text: Download the files and run your own tool on each one. The guide has ready examples for pytest, the shell and GitHub Actions.
Link: "Use the corpus", to use.html

A9. Section "Is this a program?". Two paragraphs:
No. vcf-gauntlet is a set of files and a record of results. It does not analyse your data.
It comes with one small command. The command rebuilds the files on your computer and checks that they match the published ones byte for byte. It needs Python 3.11 or newer and Git.
Then the three commands of the first code block of the usage guide. Take them from the same source as the guide, so that the two cannot differ.
Then this sentence, followed by the link "Roadmap" to docs/ROADMAP.md on GitHub:
A command that checks your own VCF for these defects is planned.

A10. Section "How to read the results". One paragraph:
Each cell in the picture and in the tables is one run: one command on one file. Every run falls into one of five groups.
Then the five groups in the order of the picture. Each shows its letter on its fill, as in the legend of the picture, then its name, then its text:
Non-zero exit: The command stopped and reported an error.
Same as input: The command finished. Its output holds the same records and contig lines as the file it was given.
Clean base: The command finished. Its output holds the same records and contig lines as the clean file.
Other output: The command finished. Its output matches neither of the two.
Exit zero without VCF output: The command finished and wrote no VCF. Validators and indexers are of this kind.
Then one paragraph:
The comparison looks at the variant records and the contig lines. It does not look at the other header lines.
Then the picture, and under it the sentence "The tables below hold the same data."

A11. Section "Words used on this site". A definition list with these fifteen entries, in this order:
VCF: Variant Call Format. A text file with one line per variant and one column per sample.
Variant: A place where the DNA of a sample differs from the reference genome.
Reference genome: The agreed standard sequence that samples are compared with.
Contig: A named sequence in the reference. In most files a contig is a chromosome, such as chr1.
Header: The lines at the top of a VCF that start with #. They describe the rest of the file.
Record: One line of a VCF below the header. It describes one variant.
REF and ALT: The reference base or bases at a variant, and the alternative found in the samples.
Genotype: What one sample carries at a variant. 0/1 means one reference copy and one alternative copy.
Indel: An insertion or a deletion of bases.
Multi-allelic site: A variant with more than one alternative.
INFO: A column that holds extra facts about a variant, such as read depth.
Tool and operation: A tool is a program, such as bcftools. An operation is one command of a tool, such as bcftools sort.
Exit status: The number that a command returns when it ends. Zero means that it reported success.
Clean base: The test file without any defect.
Defect: One deliberate change to the clean base.

A12. Small screens. Every new section reads without sideways scrolling from 320 pixels up, in the light and in the dark theme. The four items of A8 stand side by side where there is room and under each other on a phone. The menu keeps its five links.

PART B: the picture on small screens
The reviewer looked at the Task 12 picture on a phone and on a tablet. On a phone the label column alone is wider than the screen, so the first view holds no result. Between 43rem and 74rem the picture shrinks until its text is under 10 pixels high. Ten titles are cut, and VG016 and VG017 then read the same.

B1. A compact edition of the picture. "vcf-gauntlet overview --in DIR --out FILE --compact" writes it. The site draws it with the same code.
- It is at most 360 units wide and at most 800 units tall. The reviewer's sketch needs 348 by 762 units, with cells 14 units wide, rows 20 units high and text of 12 units.
- Rows stand in the same order as in the wide edition. They are labelled "base.vcf" and with the defect IDs. There are no titles.
- There is one column per operation, in the same order as in the wide edition. The operation ID stands above its column and reads from bottom to top. A wider gap separates two tools. There are no tool names.
- Cells, fills, letters and the five legend entries are those of the wide edition. The legend may take several lines.
- It carries its own caption: the project name, the package version, the four counts and the site address. The caption may take several lines. Write no date into it.
- No text is smaller than 11 units. No two labels overlap. Text contrast reaches WCAG AA. The file holds no script, no external font and no external reference.
- If the operations do not fit, stop with an error, as the wide edition does.

B2. Which edition the front page shows. Below 74rem it shows the compact edition. From 74rem up it shows the wide edition. At every width exactly one of the two is displayed. Both take their colours from the stylesheet. Each has the role "img" and its own title and description, and no id occurs twice on the page. The compact edition is drawn at its natural size and shrinks only when its box is narrower. From 320 pixels up the box of the picture never scrolls sideways, so remove its region role and its tabindex.

B3. Titles in the wide edition. With today's catalogue every row shows its full title. The label column is as wide as its longest label needs. The limits of Task 12 still hold: 1000 to 1300 units wide, no taller than wide, no text under 11 units, no overlap. A title longer than 64 characters is still cut at a word boundary and ends with an ellipsis. If two rows would then show the same text, stop with an error. Render docs/overview.svg again. The README keeps the wide edition.

B4. The message page. Under its opening sentences, one line of links jumps to the section of each tool.

PART C: the README

C1. Replace the first paragraph with this one, word for word:
A Variant Call Format (VCF) file lists the genetic variants found in a group of samples. On its way from the sequencer to a result, the file passes through many programs. vcf-gauntlet is a set of small test files, each with one known defect, together with a record of what widely used tools did with each one.

C2. Keep the counts line and the picture. Directly after the picture add a section with the heading "What it is for" and this content, word for word. The four list items link to the message index on the site, to the defect summary on the site, to docs/CATALOGUE.md and to docs/USAGE.md. The last paragraph ends with a link "Roadmap" to docs/ROADMAP.md.
Two VCF files can both look fine and still differ in small ways. One names a chromosome 1 and the other names it chr1. One counts positions from zero. One was saved by a Windows program. The next program may stop with an error, repair the file, or finish and pass the problem on. The last case is the hardest to notice, because the run looks like a success.
vcf-gauntlet works like a set of control samples for software that reads VCF. Each defect file is a clean file with one deliberate change. Each result records what one command did with one file.
- You got an error message. Search the message index for a few words of it.
- You want to understand one defect. Open it in the defect summary.
- You pass files to other people. Read the catalogue as a checklist.
- You write or run a pipeline. Follow the usage guide.
vcf-gauntlet is not an analysis program. It is a set of files and a record of results, with one small command that rebuilds the files and checks them. A command that checks your own VCF for these defects is planned.

C3. The other sections of the README stay as they are.

PART D: records and tests

D1. CHANGELOG.md under "Unreleased". docs/ROADMAP.md, under "Coverage and access": add and tick "Explain the project in plain language on the front page." and "Publish a phone-size edition of the overview picture." Add without a tick: "Check a user's own VCF for the catalogued defects."

D2. Tests.
- Section order, ids and entry links are those of A1 and A4. Every link and anchor resolves. Two builds are byte-identical.
- Every value in braces equals a value that the test computes with its own code from corpus/base.vcf, the catalogue and results/observations.jsonl.
- The three example blocks stand in the given order. Each title is linked. Each of the fifteen numbers equals a group count that the test computes with its own code. The two messages equal the first retained stderr line of bcftools-norm on VG001 and on VG015, character for character.
- The commands in "Is this a program?" equal the first code block of the usage guide.
- The five group texts of A10 and the fifteen entries of A11 are present, in order.
- Compact edition: it has exactly one cell per observation, and each cell's group equals a group that the test computes with its own code. Row labels are "base.vcf" and the IDs. It is at most 360 units wide and 800 units tall. The legend lists the five groups. The caption holds the version, the four counts and the site address. It holds no script element, no href and no date. Two renders are byte-identical.
- Wide edition: every row label equals its catalogue title and none ends with an ellipsis. The committed docs/overview.svg equals a fresh render.
- Front page: it holds both editions, the stylesheet displays the compact one below 74rem and the wide one from 74rem up, and no id occurs twice.
- README: the paragraph of C1 and the section of C2 are present word for word, and the count test of the README still passes.
- All site tests from Tasks 6, 7, 10 and 12 still hold. Change one only where this task moves or renames what it checks.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the result of step 0, the size of each picture edition in units, the five numbers and the message of each example as your page shows them, and the file list of the built site with sizes.
```
