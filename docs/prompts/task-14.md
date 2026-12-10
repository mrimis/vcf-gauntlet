````text
TASK 14: the checker

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-14.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/, results/ or examples/.

STEP 0: close Task 13
1. Read the hosted checks on pull request #11. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the checks and the Website workflow on main. Then fetch https://mrimis.github.io/vcf-gauntlet/index.html. It must return HTTP 200 and hold the heading "Small VCF files with known defects, and what real tools do with them". Report what you find.
3. Make your local main match origin/main. Create the branch task-14-checker from it.

WHY
The owner wants a tool that a researcher can give a VCF file to. The tool names the known defects that the file has, and shows what the recorded tools did with a test file that has the same defect. This task builds that tool as a command and puts it at the top of the front page. A later task puts it on a web page. The reviewer wrote the definitions and the reader texts below. Use the texts word for word. Write the code yourself. The reviewer keeps a program of its own with the same definitions and will compare the two on the corpus and on about 1,300 public test files.

PART A: the command

A1. "vcf-gauntlet check FILE [--reference FASTA] [--json OUT]".
- FILE is a VCF as plain text or as gzip, bgzip included. Tell the two apart by the first two bytes, not by the name.
- --reference names a plain FASTA. Its index must stand beside it under the same name plus ".fai". Contig names, lengths and order come from the index. Bases come from the FASTA.
- Standard library only. The command opens no network connection.
- It reads the file once, line by line. Its memory use must not grow with the number of records. It keeps a count and at most five lines of evidence for each defect.
- It splits a record into its first nine fields only. It reads the sample columns only at a site that has more than one record.
- Exit status 0: no defect found. Exit status 1: at least one defect found. Exit status 2: the file could not be checked. For status 2 print one plain sentence to stderr and no report. The cases for status 2: the file cannot be read, it is BCF, it has no #CHROM line, or the FASTA or its index is missing or unreadable. For a missing index the sentence says that "samtools faidx" writes one.

A2. Terms.
- A record is a line that does not start with "#", has at least eight tab-separated fields and a whole number as POS. Remove a carriage return at the end of a line before you read its fields. Any other non-empty line after the #CHROM line is an unreadable line. Count such lines and report the number. They belong to no defect.
- A line number counts every line of the file from 1.
- A plain allele holds only the letters A, C, G, T and N, in upper or lower case. Compare alleles and reference bases in upper case.
- The twin of a contig name is the same name with the prefix chr added or removed. MT and chrM are twins of each other.
- A block is a run of neighbouring records with the same CHROM. A site is a run of neighbouring records with the same CHROM and POS.

A3. The checks. "Count" says what the number of a finding counts.
VG001. Needs a reference. Take the names in the ##contig lines. If there are none, take the CHROM values. A name counts when the reference lacks it and has its twin. Count: names.
VG002. The file has at least one record and no ##contig line. Count: 1.
VG003. Needs a reference. Look at two lists: the ##contig lines in file order, and the contigs in the order of their first record. Keep in each list only the names that the reference has. A list counts when two neighbours in it stand the other way round in the reference. Count: lists, so 1 or 2.
VG004. A record has the same CHROM as the record before it and a smaller POS. Count: records.
VG005, VG006, VG014 and VG015. Need a reference. See A4.
VG007 and VG018. See A5.
VG008. A line ends with a carriage return and a line feed. Count: lines.
VG009. Only when the file has ##contig lines. A record names a contig that they do not list, and they list its twin. Count: records.
VG010. Needs a reference. A ##contig line has a length, the reference has that contig, and the two lengths differ. Count: lines.
VG011. A record uses an INFO key that no ##INFO line declares. An INFO field that is a single dot has no key. Count: records.
VG012. A record starts a new block for a contig that already had a block. Count: records.
VG013. Inside a site, among the records whose ALT alleles are all plain: two records have the same REF and the same ALT text. Count: every copy after the first.
VG016 and VG017. Inside a site, among the records whose ALT alleles are all plain: one REF occurs with two or more different ALT texts. That REF at that site counts once. It counts for VG017 when a GT in those records has one missing allele beside a called one, such as 0/. or .|1. Otherwise it counts for VG016. Count: sites.
VG019. REF is plain and holds a lower-case letter, or a plain ALT allele does. Count: records.
VG020. The last byte of the file, after decompression, is not a line feed. Count: 1.

A4. REF against the reference. Take every record with a plain REF whose contig is in the reference and whose bases lie inside it. Compare REF with the reference bases that start at POS, and with those that start at POS plus one.
- For each contig count the compared records (n), those that match at POS (a) and those that match at POS plus one (b). A comparison that runs past the end of the contig counts as no match.
- A contig counts for VG015 when n minus a is at least 3 and b is at least nine tenths of n. Count for VG015: contigs.
- Every record that differs at POS, on a contig that does not count for VG015, gets exactly one of three defects. VG005: REF is one base, ALT is one plain base and equals the reference base. VG014: REF is one base, ALT is one plain base, ALT differs from the reference base and the complement of REF equals it. VG006: every other such record. Count for each: records.

A5. The end bases of the alleles. Take a record with POS above 1, a plain REF and at least one plain ALT allele. Work with REF and the plain ALT alleles. Skip the record if they are all equal. Remove the last base of every allele for as long as all of them end with the same base and each of them has at least two bases. If a base was removed, the record counts for VG018. If the alleles then still end with the same base, the record counts for VG007. One record can count for both. Count for each: records.

A6. Status. Every defect ends as found, not_found or not_checked. A defect is not_checked, with the given reason, only in these cases and only when its count is zero:
- No reference was given: VG001, VG003, VG005, VG006, VG010, VG014 and VG015. Reason: needs a reference
- A reference was given and both lists of VG003 keep fewer than two names: VG003. Reason: the file and the reference share fewer than two contig names
- A reference was given and no ##contig line with a length names a contig of the reference: VG010. Reason: no ##contig line with a length names a contig of the reference
- A reference was given and no record could be compared in A4: VG005, VG006, VG014 and VG015. Reason: no record could be compared with the reference

A7. Evidence. A line of evidence is one plain statement about the checked file. Keep the first five for each defect. On the corpus files with the corpus reference the reviewer expects lines of this kind:
VG001: The file names 1. The reference names chr1.
VG002: The header has no ##contig line.
VG003: ##contig lines: chrM stands before chr1. The reference lists chr1 first.
VG004: Line 32: chr2:122 follows chr2:480.
VG005: Line 47: chr3:117 REF C, ALT G, reference G.
VG006: Line 58: chrX:134 REF A, ALT T, reference C.
VG007: Line 15: chr1:1011 AA>A.
VG008: 70 of 70 lines end with CR LF.
VG009: 20 records name 1. The header lists chr1.
VG010: chr1: the header says 7000, the reference has 6000.
VG011: INFO key DP is used in 60 records and is not declared.
VG012: Line 31: chr1 appears again after records of chr2.
VG013: chr3:117 G>C occurs 2 times, first at line 47.
VG014: Line 31: chr2:122 REF G, ALT A, reference C.
VG015: chr3: 7 of 11 records differ from the reference at POS, and 11 of 11 match at POS plus one.
VG016 and VG017: chr1:292 REF A has 2 records with ALT G and T, from line 12.
VG018: Line 34: chr2:1024 CT>CAT.
VG019: Line 11: chr1:127 a>c.
VG020: The last line does not end with a line feed.

PART B: the report

B1. The wheel carries results/observations.jsonl and results/environment.json, by the same force-include mechanism as the catalogue. An editable checkout reads them from results/. Rule 20 still holds: there is no second copy in the repository.

B2. Without --json the command prints this report to stdout. Lines in square brackets are notes for you. A name in braces is a value.
vcf-gauntlet check, version {version}
File: {file name} ({records} records, {samples} samples)
Reference: {reference file name}
[without a reference this line reads: Reference: none given. {n} checks need one.]
[only when there are unreadable lines: Unreadable lines: {n}]
[empty line]
RESULT: {found} of {all} known defects found.
[when nothing is found this line reads: RESULT: none of the {checked} defects that were checked was found.]
[empty line]
FOUND
{ID}  {title}
  VCF specification: {spec_validity of the catalogue}
  Count: {count} ({what the count counts, from A3 to A5})
  Seen in your file:
    {evidence line}
  What {n} recorded commands did with the test file that has only this defect:
    Stopped with an error: {number} ({operation IDs})
    Finished, same as the file it was given: {number} ({operation IDs})
    Finished, same as the clean file: {number} ({operation IDs})
    Finished, other output: {number} ({operation IDs})
    Finished, no VCF written: {number} ({operation IDs})
  More: https://mrimis.github.io/vcf-gauntlet/defects/{ID}.html
[one such block for each found defect, in ID order, with an empty line after each]
NOT FOUND ({number})
  {ID}  {title}
NOT CHECKED ({number})
  {ID}  {title}: {reason}
[empty line]
Recorded with: {the tool version lines of environment.json, separated by commas}
Limits: the check looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems. The tool results describe the test files of the corpus, each with one defect. Your file may behave differently.
- The five groups are the five groups of the picture, in its order. Leave out the brackets of a group that has no operation. Leave out a heading that has no entry.
- Text from the catalogue and from the results is shown as recorded (rule 19).

B3. With --json OUT the command writes the same content as JSON and prints the report as well. Top level, in this order: tool ("vcf-gauntlet"), version, file, reference (null when none), records, samples, unreadable_lines, found (the number of found defects), defects, recorded_with. defects holds one object for every catalogue entry in ID order: id, title, spec_validity, status, reason (null unless not_checked), count, unit (what the count counts, as in B2), evidence, url, recorded. recorded maps each of the five group keys of the picture to a list of operation IDs.

PART C: what readers get

C1. Catalogue. Every defect gets a required field "check" with the text below. Each defect page shows it under the heading "What the checker looks for". data/catalogue.json carries it.
VG001: With a reference. A contig named in the file is missing from the reference, and the reference has the same contig with or without the chr prefix. MT and chrM count as the same contig. The names come from the ##contig lines, or from the CHROM column when the file has no ##contig line.
VG002: The file has records and no ##contig line.
VG003: With a reference. Two contigs stand in one order in the file and in the other order in the reference. The check reads the ##contig lines and the order in which contigs first appear in the records.
VG004: A record has a smaller POS than the record before it on the same contig.
VG005: With a reference. At a variant with a single-base REF and one single-base ALT, REF differs from the reference base and ALT equals it.
VG006: With a reference. REF differs from the reference, and the record fits none of VG005, VG014 and VG015.
VG007: REF and all ALT alleles end with the same base, also after every spare shared end base is removed. Such a record can be written further to the left. Records at POS 1 are skipped.
VG008: A line ends with a carriage return and a line feed.
VG009: A record names a contig that the ##contig lines do not list, and they list the same contig with or without the chr prefix.
VG010: With a reference. A ##contig line gives a length that differs from the length of that contig in the reference.
VG011: A record uses an INFO key that no ##INFO line declares.
VG012: A contig has records, another contig follows, and then the first contig has records again.
VG013: Two records have the same CHROM, POS, REF and ALT. Records whose ALT holds a symbolic allele, a breakend, a star or a dot are not counted.
VG014: With a reference. At a variant with a single-base REF and one single-base ALT, REF and ALT both differ from the reference base, and the complement of REF equals it.
VG015: With a reference. On one contig at least three records have a REF that differs from the reference at POS, and at least nine in ten of its records match the reference one position further on.
VG016: Two or more records share CHROM, POS and REF and differ in ALT, and none of their genotypes has one missing allele beside a called one.
VG017: Two or more records share CHROM, POS and REF and differ in ALT, and at least one of their genotypes has one missing allele beside a called one, such as 0/. or ./1.
VG018: REF and all ALT alleles end with the same base, and that base can be removed while every allele keeps at least one base. Records at POS 1 are skipped.
VG019: REF, or an ALT allele made of bases, holds a lower-case letter.
VG020: The last byte of the file is not a line feed.

C2. Usage guide, both editions. A new first section "Check your own VCF" with this content, word for word. The report in it is the real output of the command for corpus/defects/VG015-positions-zero-based.vcf with corpus/reference.fa, made when the guide is rendered.
The checker reads one VCF file and looks for the defects of the catalogue. For each defect that it finds, it shows what it saw in your file and what the recorded commands did with the test file that has the same defect.
Until the next release the checker installs from the main branch. It needs Python 3.11 or newer and Git.
[code block:]
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@main"
vcf-gauntlet check my.vcf.gz
vcf-gauntlet check my.vcf.gz --reference genome.fa
[end of code block]
The file can be plain text or compressed with gzip or bgzip. The command reads it on your computer and sends nothing anywhere.
Some checks compare the file with a reference genome. Give the FASTA that the file was made with. Its index, the .fai file, must stand beside it. Without a reference those checks are listed as not checked.
Here is the report for the test file VG015 with the reference of the corpus.
[code block: the report]
A report has three lists. Found: the defect is in the file. Not found: the check ran and saw nothing. Not checked: the check could not run, and the report says why.
The command ends with status 0 when it finds nothing, with 1 when it finds a defect and with 2 when it cannot check the file. Add --json report.json to get the same content in a form for programs.
The check covers the defects of the catalogue and nothing else. A file without a finding can still have other problems. The tool results in a report belong to the test files of the corpus. They are not a forecast for your file. The checker looks at the format of a file. It does not judge variants or samples.

C3. README.md. Three changes, all word for word.
- Add this sentence at the end of the first paragraph: Its checker looks for the same defects in your own VCF.
- Directly after the picture, before "What it is for", add a section with the heading "Check your own VCF", with the same three commands as in C2 and a link "Usage guide" to docs/USAGE.md at the end:
Give the checker a VCF file. It looks for the defects of the catalogue, shows what it saw in your file, and shows what the recorded tools did with the test file that has the same defect.
[code block with the three commands]
The command reads the file on your computer and sends nothing anywhere. Some checks need the reference genome that the file was made with. The check covers the defects of the catalogue and nothing else, so a file without a finding can still have other problems.
- In the section "What it is for", add a first list item, linked to docs/USAGE.md, and replace the last paragraph. Drop its Roadmap link.
New first item: You have a VCF file. Run the checker on it.
New last paragraph: vcf-gauntlet is a set of files and a record of results, and it comes with one small program. The program checks your own VCF for the defects of the catalogue. It also rebuilds the test files and checks them. It does not judge variants or samples.

C4. Front page. Six changes, all word for word. A name in braces is a value that the page takes from the data.
a. Add this sentence at the end of the lead: Its checker looks for the same defects in your own VCF.
b. Meta description and og:description: Small VCF test files with one known defect each, a record of what widely used tools did with them, and a checker for your own VCF.
c. Put the entry link "Check your own VCF" first. It goes to the new section of d.
d. A new section "Check your own VCF" with the id check, directly after the counts and before "The problem". Its content, in this order:
Give the checker your VCF file. It looks for the {defects} defects of the catalogue. For each one that it finds, it shows what it saw in your file and what the recorded commands did with the test file that has the same defect.
[the three commands of C2, from the same source]
The command reads the file on your computer and sends nothing anywhere. Some checks need the reference genome that the file was made with.
A report starts like this. It is the real report for the test file VG015 with the reference of the corpus.
[the report of C2, from its first line to the end of its FOUND block]
The check covers the defects of the catalogue and nothing else. A file without a finding can still have other problems. The tool results belong to the test files of the corpus. They are not a forecast for your file.
[the link "The whole report and all options", to the new section of use.html]
e. The section "What you can do with it" gets a new first item. Title: You have a VCF file. Text: Run the checker on it. It names the known defects in your file and shows what the recorded commands did with the test file that has the same defect. Link: "Check your own VCF", to the new section of d.
f. The section "Is this a program?" gets this text in place of its three paragraphs. Its commands stay. Remove the Roadmap link.
First paragraph: Partly. vcf-gauntlet is a set of files and a record of results, and it comes with one small program.
Second paragraph: The program does two things. It checks your own VCF for the defects of the catalogue. It also rebuilds the test files on your computer and checks that they match the published ones byte for byte. It needs Python 3.11 or newer and Git.
[the commands that stand there now]
Last paragraph: The program looks at the format of a file. It does not judge variants or samples.
The new section and the report in it read without sideways scrolling of the page from 320 pixels up.

C5. docs/METHOD.md gets a section "The checker" with these sentences, word for word: "The checker reads one VCF and looks for the defects of the catalogue. Each defect page states what its check looks for. A finding says that the file shows the same kind of defect as a test file of the corpus. The tool results in a report are the recorded results for that test file. They are not a forecast for the checked file. A file without a finding can still have problems that the catalogue does not hold. At a single-base variant whose two alleles are complements of each other, a strand flip and an exchange look the same, and the checker counts the record for VG005."

C6. CHANGELOG.md under "Unreleased". docs/ROADMAP.md: tick "Check a user's own VCF for the catalogued defects."

```text
PART D: tests

D1. The corpus. Run the check on corpus/base.vcf and on every defect file, once with corpus/reference.fa and once without a reference. The reviewer's program gives this, and yours must give the same:
- With the reference the clean base has no finding and nothing is not_checked.
- With the reference every defect file has exactly one found defect, its own, with these counts: VG001 5, VG002 1, VG003 2, VG004 1, VG005 1, VG006 1, VG007 3, VG008 70, VG009 60, VG010 5, VG011 60, VG012 2, VG013 1, VG014 1, VG015 1, VG016 2, VG017 2, VG018 1, VG019 1, VG020 1.
- With the reference not_checked occurs in three files only. In the VG001 file: VG003, VG005, VG006, VG010, VG014 and VG015. In the VG002 file: VG010. In the VG009 file: VG005, VG006, VG014 and VG015.
- Without a reference the seven defects of A6 are not_checked in every file. The other thirteen are found in their own files with the same counts, and nothing else is found.
If your results differ, stop and report. Do not bend a definition to fit.

D2. Small made-up inputs, one test each. The expected results come from the reviewer's program.
- A record at POS 1 with GA>A, and one at POS 1 with T>TTAACT: no finding.
- TTTAT>TTTGT,T counts for VG007. CAGT>T counts for VG007. AA>A counts for VG007 only.
- TAT>TGT counts for VG018. CT>CAT counts for VG018 only. AAAC>AAACAAAC counts for VG007 and for VG018.
- A>G,<NON_REF> and AT>A,<NON_REF> and AT>AT: no finding.
- Two records C><INS> at one site: no finding. A record with ALT "." and a record with a breakend at one site: no finding.
- Two records C>G and C>T at one site give VG016. They still give VG016 when one genotype is ./. and no other allele is missing. They give VG017 when one genotype is 0/. or .|1.
- Two records at one site with different REF: no finding. Three copies of one record: VG013 with count 2.
- ALT <del> does not count for VG019. REF c does.
- With a reference: REF other base and ALT equal to the reference base gives VG005. REF equal to the complement of the reference base and ALT equal to the reference base gives VG005. REF equal to the complement of the reference base and ALT another base gives VG014. REF, ALT and the complement of REF all different from the reference base gives VG006. A deletion with a wrong REF gives VG006.
- With a reference: two records on one contig written one position too early give no VG015. Three or more give VG015 with count 1 and no VG005, VG006 or VG014 on that contig.
- A gzip copy of a file gives the same result as the plain file. A file with CR LF line ends gives the same findings as its LF twin, plus VG008.
- Status 2 for BCF, for a file without a #CHROM line and for a FASTA without an index. An unreadable line is counted and reported.
- The command opens no network connection: a test makes every socket fail and runs a check.

D3. The report and the JSON. For each found defect the five group lists equal lists that the test computes with its own code from results/observations.jsonl. The JSON holds the fields of B3 in order. The report in the usage guide equals a fresh run.

D4. The wheel. In a hosted job, build the wheel from the checkout, install it in a fresh environment and run the check on a corpus file from a folder outside the checkout. The report must equal the report from the checkout.

D5. The front page and the README. The texts of C3 and C4 are present word for word. The section check stands between the counts and "The problem". Its commands equal those of the guide. Its report equals the start of a fresh report for the VG015 file. Every link and anchor resolves, and no id occurs twice.

D6. All earlier tests still hold. Change a test of Task 13 only where this task changes the text that it checks. The catalogue tests accept the new field and reject a defect without it.

PART E: one fix from the review of Task 13

E1. In the wide picture the connector lines of vcf_assembly_checker and of vcftools cross the label vcf_validator. Place the tool labels so that no connector line crosses the label of another tool or comes closer than 3 units to it. Render docs/overview.svg again. Add a test that works out the label boxes and the connector lines from the picture and finds no crossing.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the result of step 0. Add a table of D1: file, found with count, not_checked, once with the reference and once without. Add the report text for the VG015 file. Add how long the command takes on a generated file of 1,000,000 records with three samples and on one of 50,000 records with 500 samples. The reviewer's program needs about 3 seconds and under 1 second. Add the positions of the tool labels and connector lines after E1. Add the file list of the built site with sizes.
```
````
