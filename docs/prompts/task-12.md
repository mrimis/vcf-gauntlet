```text
TASK 12: the overview picture and the message index

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-12.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/, results/ or examples/.

STEP 0: close Task 10
1. Read the hosted checks on pull request #9. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the checks and the Website workflow on main. Then fetch https://mrimis.github.io/vcf-gauntlet/use.html and https://mrimis.github.io/vcf-gauntlet/data/catalogue.json. Both must return HTTP 200. Report what you find.
3. Make your local main match origin/main. Create the branch task-12-overview from it.

PART A: one picture of all results
A1. A new command "vcf-gauntlet overview --in DIR --out FILE" writes an SVG picture of the whole results table. Standard library only. No script, no external font and no external reference inside the file.
A2. Content. One row per corpus file: the clean base first, then the defects by ID. Each row is labelled with the ID and the title. One column per operation, grouped by tool, with the tool name above its group and the operation ID above its column. One cell per observation.
A3. Each cell shows one of five groups, the same groups as the summary table: non-zero exit, same as input, clean base, any other output, and exit zero without a VCF output. Each group has its own fill and its own one-letter mark inside the cell, so that colour never carries the meaning alone. A legend names the five groups with the words the site already uses.
A4. The picture carries its own caption: the project name, the package version, the four counts and the site address. Write no date into it.
A5. Size and legibility. The picture is between 1000 and 1300 units wide and no taller than its width. No text is smaller than 11 units. No two labels overlap. A title that is too long for its space is cut at a word boundary and ends with an ellipsis. Text contrast reaches WCAG AA against its background.
A6. Two renderings from the same code. docs/overview.svg uses fixed colours on a white background, so that it reads the same on a light and a dark page. The front page of the site shows the picture inline, above the defect summary, and takes its colours from the stylesheet so that it follows the light and the dark theme. On screens narrower than 43rem the inline picture scrolls sideways inside its own box.
A7. Accessibility. The inline picture has role "img", a title and a description. A sentence under it says that the tables below hold the same data.
A8. README.md shows docs/overview.svg directly under the counts line, with an alt text that states the four counts.
A9. Tests. The committed docs/overview.svg equals a fresh render. Two renders are byte-identical. The picture has exactly one cell per observation, and each cell's group equals a group that the test computes from results/observations.jsonl with its own code. The legend lists the five groups. The file holds no script element, no href to another host and no date.

PART B: find a problem by its message
B1. A new page messages.html lists every distinct line that a tool printed in the retained excerpts: the stderr tail and the report head of every observation.
B2. Order and grouping. One section per tool. Inside a tool, two lists: lines printed only for defect files, then lines printed for the clean base as well. Lines are sorted by their text.
B3. Each entry shows the line exactly as recorded (rule 19), and under it every observation that printed it: the operation, the file with its ID and title, and the status badge. Each observation links to its block on the defect page or on base.html.
B4. Each entry has a stable id built from the tool and the line, so that a link can point at one message.
B5. The page opens with three plain sentences: what the page is, that only the last three stderr lines and the first three report lines of each run are kept, and that a line printed for the clean base as well does not point to a defect.
B6. Links to the page: a fourth entry link on the front page, "Find by message", and one sentence in the "Read the published observations" section of the usage guide in both editions. The menu keeps its five links.
B7. The reviewer counted 97 entries: 83 printed only for defect files and 14 printed for the clean base as well. Per tool: bcftools 28, cyvcf2 6, gatk 17, htslib 3, plink2 5, pysam 3, vcf_assembly_checker 12, vcf_validator 18, vcftools 5. If your counts differ, stop and report.
B8. Tests. Every retained line of every observation appears exactly once under its tool, character for character, with a link to every observation that printed it. The split between the two lists equals a split that the test computes with its own code. Every link and anchor resolves. Two builds are byte-identical. All site tests from Tasks 6, 7 and 10 still hold for the new page.

PART C: records
C1. CHANGELOG.md under "Unreleased". docs/ROADMAP.md: add and tick one item for the picture and one for the message page under "Coverage and access".
C2. docs/METHOD.md: one short section that states how the five groups of the picture follow from status and output class.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the result of step 0, the size of the picture in units, the number of entries on the message page for each tool and list, and the file list of the built site with sizes.
```
