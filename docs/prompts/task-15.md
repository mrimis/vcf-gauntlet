```text
TASK 15: the fixer, and a cite line in every report

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-15.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/, results/ or examples/.

STEP 0: close Task 14
1. Read the hosted checks on pull request #12. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the checks and the Website workflow on main. Then fetch https://mrimis.github.io/vcf-gauntlet/index.html. It must return HTTP 200 and hold the text "vcf-gauntlet check my.vcf.gz". Report what you find.
3. Make your local main match origin/main. Create the branch task-15-fixer from it.

WHY
The checker names the known defects of a file. The owner wants the next step in the same tool: a command that repairs what can be repaired safely and says plainly what it left. Safely has one meaning here. The fixer never changes a position, an allele or a genotype. It changes how a file is written. The reviewer wrote the rules and the reader texts below and keeps a program of its own with the same rules. That program gives back the clean base, byte for byte, from 11 of the 20 defect files, and from 1,023 files that hold up to ten defects at once. The reviewer will compare your program with it on the corpus, on those files and on about 1,300 public test files. Use the texts word for word. Write the code yourself.

PART A: the command

A1. "vcf-gauntlet fix FILE --out OUT [--reference FASTA] [--json REPORT]".
- FILE and --reference are read exactly as the check command reads them.
- The command never changes FILE. It writes OUT, and only when the whole run succeeded. OUT must not exist before the run. Working files stand in the folder of OUT. Remove them at the end, also after an error.
- OUT is plain text. When its name ends in ".gz" or ".bgz", OUT is BGZF (A7).
- Standard library only. The command opens no network connection. All file work is in binary mode, so the bytes are the same on every platform.
- Memory use must not grow with the number of records, also when the records have to be sorted. Use working files for that.
- Exit status 0: the output file has no finding. Exit status 1: the output file has at least one finding. Exit status 2: nothing was written. For status 2 print one line to stderr and no report. The line starts with "vcf-gauntlet: ", as the check command does it.

A2. Rounds. The fixer works in rounds. A round is: check the file with the checker of Task 14, then apply the fixes of A3 for the defects that this check found, as far as A4 allows. The next round starts from the rewritten file. Stop when a round has no fix to apply, when a rewrite changes nothing, or after three rewrites. Then check the last file once more. The first check is the "before" of the report. The last check is the "after".
- A fix is applied only for a defect that the check of its round found. A file without a finding comes out with the same lines as FILE.
- A rewrite that changes no byte does not count as a rewrite.
- When no rewrite counts, OUT is still written. It then holds the same lines as FILE.

A3. The fixes. The terms are those of Task 14: record, plain allele, twin, block and site.
VG008. Every CR LF becomes LF. This comes first in its round, before the lines are read.
VG001. Take the names in the ##contig lines and the CHROM values. A name gets its twin when the reference lacks the name and has the twin. Change the ID of the ##contig lines and the CHROM values. Change nothing else in a line.
VG009. A record whose CHROM the ##contig lines do not list, while they list its twin, gets the twin as CHROM.
VG002. Write one line "##contig=<ID={name},length={length}>" for every contig of the reference, in the order of the reference. The lines stand directly before the first line that starts with ##INFO, ##FILTER, ##FORMAT or ##ALT. If there is no such line, they stand directly before the #CHROM line.
VG010. In every ##contig line whose contig the reference has with another length, the length becomes the length of the reference. Nothing else in the line changes.
VG003. The ##contig lines get a new order: first the contigs that the reference has, in the order of the reference, then the other contigs, in the order in which they stood. The ##contig lines keep the places in the header that ##contig lines had. The check of VG003 has two lists. When its second list counts, the one with the contigs in the order of their first record, the records are sorted with the reference order (see Sorting).
VG004 and VG012. The records are sorted (see Sorting).
Sorting. One stable sort of all records by two keys: the rank of the contig, then POS as a number. Records with the same contig and POS keep their order. The rank of a contig is its place in the order of first appearance in the records. In a round that sorts for VG003 the rank is instead: first the contigs that the reference has, in the order of the reference, then the other contigs, in their order of first appearance.
VG019. In every record, REF goes to upper case when it is plain, and every plain ALT allele goes to upper case. Other alleles stay as they are.
VG013. Inside a site, among the records whose ALT alleles are all plain: a record line that equals an earlier line of that site, byte for byte, is dropped. This comes after the other fixes of the round and after sorting, on the lines as they will be written.
VG020. A line feed is added at the end of the file.
Order inside a round: VG008, then the header (VG001, VG002, VG010, VG003), then the records (VG001, VG009, VG019), then sorting, then VG013, then VG020.
The other nine defects are never fixed: VG005, VG006, VG007, VG011, VG014, VG015, VG016, VG017 and VG018.

A4. When a fix is held back. Four conditions hold a fix back in a round. They are tested against the check and the file of that round. A fix that is held back in one round can be applied in a later round.
- VG001 and VG009: a record has a square bracket in ALT.
- VG001: the twin of a name that would change already occurs in the file, as a ##contig name or as a CHROM value.
- VG002: no reference was given.
- VG002 and VG010: one of VG005, VG006, VG014 and VG015 is found or is not_checked. So contig lengths are taken from the reference only when at least one record was compared with it and none differs.
The reason in the report. For every defect that the last check finds, test these lines in their order against the last check and the last file. The first one that holds gives the reason.
- VG001 and VG009, a record has a square bracket in ALT: "The file has breakend alleles. They hold contig names, so the fixer changed no contig name."
- VG001, the twin of a name that would change already occurs in the file: "A contig name and its twin both occur in the file, so the fixer changed no contig name."
- VG002, no reference was given: "The fixer needs a reference for this. Run it again with --reference."
- VG002 and VG010, one of VG005, VG006, VG014 and VG015 is found: "Records of the file differ from this reference, so the fixer took no contig lengths from it."
- VG002 and VG010, one of VG005, VG006, VG014 and VG015 is not_checked: "No record could be compared with this reference, so the fixer took no contig lengths from it."
- VG013: "The copies differ in another column. The fixer drops exact copies only."
- Any other of the eleven defects of A3: "The defect is still found after the fix."
- A defect that is never fixed: the text of its catalogue field "fix" (C1).

A5. Lines that are not records.
- An empty line after the #CHROM line stays where it is. In a round that sorts the records, the empty lines are written after the last record, in their order.
- When a round has a fix to apply and the file has, after the #CHROM line, a non-empty line that is not a record: status 2, with the line "The file has {n} lines after the #CHROM line that are not records. The fixer does not rewrite such a file." For one line: "The file has 1 line after the #CHROM line that is not a record. The fixer does not rewrite such a file."
- When a round has a fix to apply and the file has, before the #CHROM line, a non-empty line that does not start with "#": status 2, with the line "The file has {n} lines before the #CHROM line that do not start with #. The fixer does not rewrite such a file." For one line: "The file has 1 line before the #CHROM line that does not start with #. The fixer does not rewrite such a file."
- When no round has a fix to apply, such a file is written out as it is.

A6. The other cases of status 2.
- Every case of status 2 of the check command, with the same line.
- OUT exists: "The output file exists already. The fixer does not overwrite a file."
- The folder of OUT does not exist: "The folder of the output file does not exist."
- A comparison of A8 fails: "The fixer could not verify its output. It wrote nothing."

A7. BGZF. Write it with zlib from the standard library. The format is section 4.1 of https://samtools.github.io/hts-specs/SAMv1.pdf.
- The file is a series of gzip members. Each member holds at most 65,280 bytes of the text, compressed at level 6 as a raw deflate stream.
- A member starts with the 12 bytes 1f 8b 08 04 00 00 00 00 00 ff 06 00, then the 4 bytes 42 43 02 00, then the total size of the member minus 1 as a 2-byte little-endian number. Then comes the deflate stream. Then come the CRC-32 of the text of the member and the length of that text, each as a 4-byte little-endian number.
- After the last member comes the end marker, the 28 bytes 1f 8b 08 04 00 00 00 00 00 ff 06 00 42 43 02 00 1b 00 03 00 00 00 00 00 00 00 00 00.
- No member is larger than 65,536 bytes in total.

A8. The fixer checks its own work.
- In every round, take for each record the line as it should be written after the fixes of this round, before copies are dropped. Count these lines. Add up their SHA-256 values as numbers, modulo 2 to the power 256.
- After the rewrite, read the rewritten file back from disk. Count its record lines together with the lines that were dropped as copies, and add up their SHA-256 values in the same way.
- The two counts must be equal, the two sums must be equal, and the count must equal the number of records that the round started from.
- After OUT is written, read OUT back from disk, through the decompression when it is BGZF. Its bytes must equal the bytes of the last file.
- If a comparison fails: status 2 and no OUT.

PART B: the reports

B1. Without --json the fix command prints this report to stdout. Lines in square brackets are notes for you. A name in braces is a value.
vcf-gauntlet fix, version {version}
File: {file name} ({records of the first check} records, {samples} samples)
Reference: {reference file name}
[without a reference this line reads as in the check report: Reference: none given. {n} checks need one.]
Output: {name of OUT} ({plain text or BGZF}, {records of the last check} records)
[only when the first check counted unreadable lines: Unreadable lines: {n}]
[empty line]
BEFORE: {found} of {all} known defects found.
[when the first check found nothing: BEFORE: none of the {checked} defects that were checked was found.]
AFTER: {found} of {all} known defects found in the output.
[when the last check found nothing: AFTER: none of the {checked} defects that were checked was found in the output.]
[empty line]
FIXED
{ID}  {title}
  Found: {count} ({unit})
  Done: {line of B2}
  [only for a defect that the first check did not find: Note: the first check did not find this defect. It showed after another fix.]
[one such block for each fixed defect, in ID order, with an empty line after each]
NOT FIXED
{ID}  {title}
  Found: {count} ({unit})
  Why: {reason of A4}
  [the same Note line, under the same condition]
  More: https://mrimis.github.io/vcf-gauntlet/defects/{ID}.html
[one such block for each defect that the last check found, in ID order, with an empty line after each]
NOT CHECKED ({number})
  {ID}  {title}: {reason}
[an empty line after this list, when it is printed]
Verified: the fixer read its output back. Apart from the fixes listed above, every record line is the same as in the input.
[when no rewrite counted, this line reads: Nothing was changed. The output holds the same lines as the input.]
Cite: {B5}
For a methods section: {B5}
Limits: the fixer repairs only what it can repair without changing a position, an allele or a genotype. The check after the fix looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems.
- FIXED lists every defect that the last check does not find and that either got a fix or was found by the first check. Its count and unit come from the first check that found it.
- NOT FIXED lists every defect that the last check finds, with the count and unit of the last check.
- NOT CHECKED is the list of the last check.
- Leave out a heading that has no entry.

B2. The line after "Done:". A number adds up over the rounds.
VG001: "1 contig name was changed to the name that the reference uses, in the ##contig lines and in the CHROM column." For a larger number: "{n} contig names were changed to the names that the reference uses, in the ##contig lines and in the CHROM column."
VG002: "1 ##contig line was written from the reference." For a larger number: "{n} ##contig lines were written from the reference."
VG003: "The contigs were put into the order of the reference."
VG004: "The records of each contig were sorted by POS."
VG008: "1 line now ends with a line feed alone." For a larger number: "{n} lines now end with a line feed alone."
VG009: "1 record got the contig name that the ##contig lines use." For a larger number: "{n} records got the contig name that the ##contig lines use."
VG010: "1 ##contig line got the length from the reference." For a larger number: "{n} ##contig lines got the length from the reference."
VG012: "The records of each contig were put into one block."
VG013: "1 exact copy of a record line was dropped." For a larger number: "{n} exact copies of a record line were dropped."
VG019: "1 record got its bases in upper case." For a larger number: "{n} records got their bases in upper case."
VG020: "A line feed was added after the last line."
A defect that the first check found, that the last check does not find and that got no fix of its own: "The defect is not found any more after the fixes above."
The numbers count: names for VG001, lines for VG002, VG008 and VG010, records for VG009 and VG019, dropped lines for VG013.

B3. With --json REPORT the fix command writes the same content as JSON and prints the report as well. REPORT must not be FILE, OUT, the FASTA or its index. Top level, in this order: tool ("vcf-gauntlet"), version, command ("fix"), file, reference (null when none), output, format ("plain text" or "BGZF"), rounds (the number of rewrites), records_in, records_out, dropped_copies, unreadable_lines, fixed, not_fixed, before, after, citation.
- fixed holds one object for each block of FIXED: id, title, count, unit, done, new. new is true when the first check did not find the defect.
- not_fixed holds one object for each block of NOT FIXED: id, title, count, unit, reason, new, url.
- before and after are the whole reports of the first and the last check, as "check --json" writes them.
- citation is the object of B5.

B4. The check command changes in three places.
- In every block of FOUND, directly before the line "More:", a new line: "  Fix: {the catalogue field fix of this defect}".
- Directly before the line "Limits:", the two lines "Cite: {B5}" and "For a methods section: {B5}".
- JSON: every object of defects gets two more keys at its end: fixable (true for the eleven defects of A3, false for the others) and fix (the catalogue text). The top level gets one more key at its end: citation.

B5. Cite and methods.
- Cite: "Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version {version}. Zenodo. https://doi.org/10.5281/zenodo.25027971". Today the author and the title stand in the code of the About page and again in the code of the usage guide. Put them in one place, next to the DOI, and let the About page, the usage guide and the two reports take them from there.
- Methods, check command. First sentence: "The VCF file was checked with vcf-gauntlet {version} (https://doi.org/10.5281/zenodo.25027971)." Second sentence, when defects were found: "The check found {found} of the {all} catalogued defects: {their IDs, separated by a comma and a space}." When none was found and every check ran: "The check found none of the {all} catalogued defects." When none was found and some checks did not run: "The check found none of the {checked} catalogued defects that it could look for." Third sentence, only when checks did not run: "{not_checked} of its {all} checks did not run."
- Methods, fix command. First sentence: "The VCF file was passed through the fixer of vcf-gauntlet {version} (https://doi.org/10.5281/zenodo.25027971)." Second sentence, when defects were fixed: "The fixer repaired {fixed} of the {all} catalogued defects: {IDs}." Otherwise: "The fixer repaired no defect." Third sentence, when NOT FIXED has entries: "The output file still had {number} of the catalogued defects: {IDs}." When it has none and every check of the last check ran: "The check of the output file found none of the {all} catalogued defects." When it has none and some checks did not run: "The check of the output file found none of the {checked} catalogued defects that it could look for." Fourth sentence, only when checks of the last check did not run: "{not_checked} of its {all} checks did not run."
- The sentences stand on one line, with one space between them.
- citation in JSON: an object with the keys cite and methods, each holding its text without the label.

B6. Reports must print on every console. Before a report is written, set stdout so that a character which its encoding lacks is written as a backslash escape. The exit status stays the normal one. Today such a character ends the check command with status 2 and a codec message.

PART C: what readers get

C1. Catalogue. Every defect gets a required field "fix" with the text below. Each defect page shows it under the heading "What the fixer does", directly after "What the checker looks for". data/catalogue.json carries it, together with a key fixable that is true for the eleven defects of A3. The list of catalogue fields in the usage guide gets the row: fix, "What the fixer does with the defect in a VCF supplied by the reader."
VG001: With a reference. The fixer gives every contig the name that the reference uses, in the ##contig lines and in the CHROM column. It changes no name when the file has breakend alleles, or when a name and its twin both occur in the file.
VG002: With a reference. The fixer writes one ##contig line for every contig of the reference, with its length. It does so only when the records of the file agree with the reference.
VG003: With a reference. The fixer puts the ##contig lines and the records into the contig order of the reference.
VG004: The fixer sorts the records of each contig by POS. Records with the same POS keep their order.
VG005: The fixer leaves this defect alone. A repair would exchange alleles and change genotypes.
VG006: The fixer leaves this defect alone. It cannot know the right allele.
VG007: The fixer leaves this defect alone. A repair would change positions and alleles.
VG008: The fixer ends every line with a line feed alone.
VG009: The fixer gives every record the contig name that the ##contig lines use. It changes no name when the file has breakend alleles.
VG010: With a reference. The fixer writes the length from the reference into each ##contig line. It does so only when the records of the file agree with the reference.
VG011: The fixer leaves this defect alone. It cannot know the type and number of an undeclared key.
VG012: The fixer puts all records of a contig into one block and sorts them by POS. The blocks follow the order in which the contigs first appear.
VG013: The fixer drops a record line that is an exact copy of an earlier line at the same site. Copies that differ in any column stay.
VG014: The fixer leaves this defect alone. A repair would change alleles.
VG015: The fixer leaves this defect alone. A repair would change positions.
VG016: The fixer leaves this defect alone. A repair would join records and change genotypes.
VG017: The fixer leaves this defect alone. A repair would join records and change genotypes.
VG018: The fixer leaves this defect alone. A repair would change alleles.
VG019: The fixer writes the bases of REF and ALT in upper case.
VG020: The fixer adds a line feed after the last line.

C2. Usage guide, both editions. A new second section "Fix what can be fixed", directly after "Check your own VCF", with this content, word for word. The report in it is the real output of "vcf-gauntlet fix corpus/defects/VG009-chrom-unprefixed-in-records.vcf --out fixed.vcf.gz --reference corpus/reference.fa", made when the guide is rendered.
The fixer writes a repaired copy of your VCF. Your own file stays as it is.
It repairs only what it can repair without changing a position, an allele or a genotype: line ends, the case of bases, contig names, ##contig lines, the order of records, and exact copies of a record line. It leaves every other defect alone and says so in its report.
[code block:]
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz --reference genome.fa
[end of code block]
The output is plain text, or BGZF when its name ends in .gz or .bgz. BGZF is the kind of gzip file that bgzip writes and that tabix can index. The fixer does not overwrite a file.
[in this paragraph the first word BGZF is a link to https://www.htslib.org/doc/bgzip.html, the manual page that describes the format. Rule 7.]
Four fixes need the reference genome that the file was made with: contig names, missing ##contig lines, contig lengths and contig order. The fixer takes contig lengths from a reference only when the records of the file agree with it.
Here is the report for the test file VG009 with the reference of the corpus.
[code block: the report]
A report has up to three lists. Fixed: the defect was found and is not in the output. Not fixed: the defect is in the output, and the report says why. Not checked: the check could not run.
The fixer checks its own work. After a fix it reads its output back and compares it with the input, record by record. If the two differ in more than the fixes, it writes nothing.
The command ends with status 0 when the output has no finding, with 1 when a defect is left and with 2 when it wrote nothing. It writes nothing when the output file exists already. It also writes nothing when a fix is due and the file has a line that is neither a header line nor a record.
What the fixer does for each defect:
[a list with one item for each defect, in ID order: {ID} {title}: {catalogue field fix}]
In the section "Check your own VCF" the report changes with B4. Change nothing else there.

C3. README.md. Three changes, all word for word.
- In the first paragraph, replace the sentence "Its checker looks for the same defects in your own VCF." with: Its checker looks for the same defects in your own VCF, and its fixer repairs the ones that it safely can.
- Directly after the section "Check your own VCF", add a section with the heading "Fix what can be fixed", with the two commands of C2 and a link "Usage guide" to docs/USAGE.md at the end:
The fixer writes a repaired copy of your file and leaves your own file as it is. It repairs what it can repair without changing a position, an allele or a genotype, and it names the defects that it leaves.
[code block with the two commands]
After a fix it reads its output back and compares it with the input, record by record.
- In the section "What it is for", replace the last paragraph with: vcf-gauntlet is a set of files and a record of results, and it comes with one small program. The program checks your own VCF for the defects of the catalogue and repairs the ones that it safely can. It also rebuilds the test files and checks them. It does not judge variants or samples.

C4. Front page. Six changes, all word for word. A name in braces is a value that the page takes from the data. {fixable} is the number of defects that A3 has a fix for.
a. In the lead, replace the sentence "Its checker looks for the same defects in your own VCF." with: Its checker looks for the same defects in your own VCF, and its fixer repairs the ones that it safely can.
b. Meta description and og:description: Small VCF test files with one known defect each, a record of what widely used tools did with them, and a checker and a fixer for your own VCF.
c. The entry link "Fix what can be fixed" comes second, directly after "Check your own VCF". It goes to the new section of d.
d. A new section "Fix what can be fixed" with the id fix, directly after the section check and before "The problem". Its content, in this order:
The fixer writes a repaired copy of your file. Your own file stays as it is. It repairs {fixable} of the {defects} defects: the ones that it can repair without changing a position, an allele or a genotype. It names the others and leaves them alone.
[the two commands of C2, from the same source]
Here is the real report for the test file VG009 with the reference of the corpus.
[the report of C2, from its first line to its line "Verified:"]
After a fix the fixer reads its output back and compares it with the input, record by record. If the two differ in more than the fixes, it writes nothing.
[the link "What the fixer does for each defect", to the new section of use.html]
e. In the section "What you can do with it", the first item gets this text and a second link, "Fix what can be fixed", to the section of d: Run the checker on it. It names the known defects in your file and shows what the recorded commands did with the test file that has the same defect. Then run the fixer. It repairs what it safely can.
f. In the section "Is this a program?", replace the second paragraph with: The program does three things. It checks your own VCF for the defects of the catalogue. It writes a repaired copy of your VCF where a repair changes no position, allele or genotype. It also rebuilds the test files on your computer and checks that they match the published ones byte for byte. It needs Python 3.11 or newer and Git.
In the section check the report changes with B4. The new section and the report in it read without sideways scrolling of the page from 320 pixels up.

C5. docs/METHOD.md gets a section "The fixer", after "The checker", with these sentences, word for word: "The fixer applies a fix only for a defect that the checker found, so a file without a finding comes out with the same lines. It checks the file, applies the fixes and checks the result, at most three times, because one fix can uncover another defect. It changes line ends, the case of bases, contig names, ##contig lines and the order of records, and it drops a record line that is an exact copy of an earlier line at the same site. It changes no position, no allele and no genotype. It changes contig names in the ##contig lines and in the CHROM column and nowhere else, and it changes no name in a file with breakend alleles. It takes contig lengths from a reference only when a check compared at least one record with that reference and found none of VG005, VG006, VG014 and VG015. After each rewrite the fixer reads its output back and compares it with its input: the number of records, and a sum of the SHA-256 values of the record lines, which does not depend on their order. With the reference of the corpus, the fixer gives back the clean base byte for byte from 11 of the 20 defect files. Without a reference it does so from 7."

C6. CHANGELOG.md under "Unreleased". docs/ROADMAP.md: add a ticked item directly after "Check a user's own VCF for the catalogued defects.": "Repair a user's own VCF where a repair changes no position, allele or genotype."

PART D: tests

D1. The corpus. Run the fix on corpus/base.vcf and on every defect file, once with corpus/reference.fa and once without a reference. The reviewer's program gives this, and yours must give the same.
- With the reference, the output equals corpus/base.vcf byte for byte for base.vcf and for VG001, VG002, VG003, VG004, VG008, VG009, VG010, VG012, VG013, VG019 and VG020. Each of these defect files has one entry in FIXED, its own, and no entry in NOT FIXED. One rewrite each.
- With the reference, the output equals the input byte for byte for the other nine defect files. Each has no entry in FIXED and one entry in NOT FIXED, its own, with its catalogue text as the reason. No rewrite.
- Without a reference, the output equals corpus/base.vcf for base.vcf and for VG004, VG008, VG009, VG012, VG013, VG019 and VG020. The output equals the input for the other thirteen. Of those, VG002 stands in NOT FIXED with the reason "The fixer needs a reference for this. Run it again with --reference.", and VG007, VG011, VG016, VG017 and VG018 stand in NOT FIXED with their catalogue texts. The other seven are not checked.
- The Done lines with the reference: 5 names for VG001, 5 lines for VG002, 70 lines for VG008, 60 records for VG009, 5 lines for VG010, 1 copy for VG013, 1 record for VG019.
- A second run on any output changes nothing: no rewrite, the same bytes.
If your results differ, stop and report. Do not bend a rule to fit.

D2. Small made-up inputs, one test each. The expected results come from the reviewer's program. "Clean" means: the same file without the defects that the test put in.
- Names without the prefix in the ##contig lines and in CHROM, and wrong contig lengths, with a reference: clean after two rewrites. FIXED holds VG001 and VG010, and VG010 has the Note line.
- No ##contig lines, with a matching reference: clean after one rewrite. Without a reference: no rewrite, VG002 in NOT FIXED.
- No ##contig lines and names without the prefix in CHROM, with a reference: clean after two rewrites. FIXED holds VG001 and VG002.
- A wrong contig length and one record whose REF differs from the reference: no rewrite. VG006 and VG010 in NOT FIXED, VG010 with the reason "Records of the file differ from this reference, so the fixer took no contig lengths from it."
- A wrong contig length, and all records on a contig that the reference lacks: no rewrite. VG010 in NOT FIXED with the reason "No record could be compared with this reference, so the fixer took no contig lengths from it."
- No ##contig lines and one record whose REF differs from the reference: no rewrite. VG002 in NOT FIXED with the reason "Records of the file differ from this reference, so the fixer took no contig lengths from it."
- CHROM without the prefix against the header, and one record with ALT G]chrU:7]: no rewrite. VG009 in NOT FIXED with the breakend reason.
- ##contig lines for T and for chrT, a reference with chrT, records on both: no rewrite. VG001 in NOT FIXED with the twin reason.
- Names without the prefix in the ##contig lines, and one record on a contig that the header does not list, also without the prefix, with a reference that has all of them with the prefix: one rewrite renames that record too.
- Records of one contig under two names, chrT and T, with ##contig lines for chrT, no reference, the T record with the smaller POS standing second: clean after two rewrites. FIXED holds VG004 and VG009.
- Two record lines at one site that differ only in ID: no rewrite. VG013 in NOT FIXED with the reason "The copies differ in another column. The fixer drops exact copies only."
- Three equal record lines: two are dropped. Equal lines with another record of the same site between them: the later copy is dropped.
- Two equal lines with ALT <INS>: both stay.
- REF a with ALT c,<DEL> becomes A with C,<DEL>. ALT <del> stays. REF t with ALT tga becomes T with TGA.
- Two records with the same POS in an unsorted contig keep their order after the sort.
- Records chrU, chrT, chrU, chrT with ##contig lines in the order chrT, chrU. Without a reference: one block for chrU, then one for chrT, each sorted. With a reference that lists chrT first: chrT, then chrU.
- ##contig lines chrQ, chrU, chrT and records in that order, with a reference that holds chrT and chrU: the lines become chrT, chrU, chrQ, and the records follow the same order.
- An empty line between records and one at the end, with a fix that does not sort: both stay in place. With a fix that sorts: the empty line stands after the last record.
- A non-empty line that is not a record, with a fix due: status 2 and the line of A5. With two such lines: the plural line. With no fix due: status 0 and the same lines in OUT.
- A line "stray line" before the #CHROM line, with a fix due: status 2 and the line of A5.
- A file whose last line ends with CR and has no LF: two rewrites. FIXED holds VG008 with the Note line, and VG020.
- A clean file with CR LF line ends: one rewrite, and OUT equals its LF twin.
- A header without records: no rewrite, status 0.
- OUT exists: status 2, and OUT is untouched. OUT is FILE: status 2, and FILE is untouched. The folder of OUT is missing: status 2.
- A gzip copy of a file gives the same OUT as the plain file.
- No network: a test makes every socket fail and runs a fix.
- No working file is left in the folder of OUT, after a success and after a status 2.

D3. Several defects in one file. For every ordered pair of the eleven defects of A3, apply the injector of the first to the clean base and the injector of the second to the result. Skip a pair when the second injector raises an error or changes nothing. Skip the pair VG020 then VG003, whose result glues two records into one line. The reviewer's program gets 95 files this way. With the reference it gives back the clean base from every one, byte for byte, 86 with one rewrite and 9 with two. Yours must do the same. Rule 16 holds: the expected file is the clean base and no injector code runs in the comparison.

D4. BGZF.
- For an OUT of at least 300,000 bytes of text: every member starts with the bytes of A7, no member is larger than 65,536 bytes, the file ends with the end marker, there are at least five members, and the gzip module of Python reads the text back unchanged.
- An OUT with a name that ends in .vcf holds no gzip bytes.
- Hosted, in the job "Linux tool observations", after its comparison step: fix corpus/defects/VG004-positions-unsorted.vcf with the reference into a file fixed.vcf.gz. Then "bgzip -t fixed.vcf.gz" must end with status 0, "tabix -p vcf fixed.vcf.gz" must end with status 0, and the output of "bcftools view --no-header fixed.vcf.gz" must equal the record lines of corpus/base.vcf. Rule 20 holds: this step writes nothing under results/.

D5. Memory. A test builds a file of 200,000 records in which every record stands before a smaller position, fixes it under tracemalloc and finds a peak below 16 MB. The same test checks that OUT is sorted and holds all 200,000 records.

D6. The reports.
- The fix report for the VG009 file with the reference, written to fixed.vcf.gz, equals the text below, apart from the version when that has changed.
- The JSON of B3 and B4 holds its keys in the given order. citation holds the same two texts as the report.
- Every line of B2, both forms, and every reason of A4 occurs in a test.
- The check report of the VG015 file with the reference holds the line "  Fix: The fixer leaves this defect alone. A repair would change positions." directly before its line "More:", and ends with the lines Recorded with, Cite, For a methods section and Limits, in this order.
- B6: with PYTHONIOENCODING=ascii, a check whose evidence line holds a contig name with the Greek letter mu (U+03BC) ends with status 1 and prints its report, with a backslash escape in place of the letter.
- The reports in the usage guide and on the front page equal fresh runs.

D7. The wheel. The hosted job "Installed checker wheel" also runs the fix on a corpus file from the folder outside the checkout and compares the report with the report from the checkout.

D8. The front page and the README. The texts of C3 and C4 are present word for word. The section fix stands between the section check and "The problem". Its commands equal those of the guide. Its report equals the start of a fresh fix report for the VG009 file. Every link and anchor resolves, and no id occurs twice.

D9. All earlier tests still hold. Change a test of Task 13 or Task 14 only where this task changes the text that it checks. The catalogue tests accept the new field and reject a defect without it.

THE REPORT FOR D6
vcf-gauntlet fix, version 0.1.0
File: VG009-chrom-unprefixed-in-records.vcf (60 records, 3 samples)
Reference: reference.fa
Output: fixed.vcf.gz (BGZF, 60 records)

BEFORE: 1 of 20 known defects found.
AFTER: none of the 20 defects that were checked was found in the output.

FIXED
VG009  CHROM values without the chr prefix, header unchanged
  Found: 60 (records)
  Done: 60 records got the contig name that the ##contig lines use.

Verified: the fixer read its output back. Apart from the fixes listed above, every record line is the same as in the input.
Cite: Mrinal Mishra. vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour. Version 0.1.0. Zenodo. https://doi.org/10.5281/zenodo.25027971
For a methods section: The VCF file was passed through the fixer of vcf-gauntlet 0.1.0 (https://doi.org/10.5281/zenodo.25027971). The fixer repaired 1 of the 20 catalogued defects: VG009. The check of the output file found none of the 20 catalogued defects.
Limits: the fixer repairs only what it can repair without changing a position, an allele or a genotype. The check after the fix looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the result of step 0. Add a table of D1: file, output (clean base, same as input or other), FIXED, NOT FIXED, number of rewrites, once with the reference and once without. Add the numbers of D3: pairs tried, pairs skipped and why, files made, files given back as the clean base, rewrites. Add the fix report for the VG009 file. Add how long the fix takes, and its peak memory, on a generated file of 1,000,000 records with three samples: once with CR LF line ends and nothing else to fix, and once with two neighbouring records out of order. Add the file list of the built site with sizes.
```
