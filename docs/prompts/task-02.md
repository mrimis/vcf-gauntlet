```text
TASK 2: review follow-ups, the defect framework and the first eight defects

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-02.md, inside one fenced text block. Convert docs/prompts/task-01.md to the same form, without escapes.

STEP 0: close Task 1
1. With the GitHub CLI, wait for the hosted checks on pull request #1 and report each of the six jobs. If they have not finished after 20 minutes, stop and report.
2. If all six passed, squash-merge pull request #1 and delete its branch. Skip this if it is already merged.
3. If any job failed, stop here. Report the job name and the tail of its log.
4. Make your local main match origin/main. Create the branch task-02-defects from it.

PART A: follow-ups from the review of Task 1
A1. Base genotypes. Both multi-allelic sites carry the same genotype row, and no sample is 1/2. Change that. The two sites must have different genotype rows, and at least one sample at one of them must be 1/2. Add a build invariant and a test. No other record may change. Show the diff of corpus/base.vcf in your report.
A2. CI. Run the workflow on pull requests and on pushes to main only, so one commit is not tested twice. Move actions/checkout and actions/setup-python to their newest major versions. Read the tags from the action repositories, not from memory. The hosted run must show no deprecation warning.
A3. Dev tools. Pin ruff, mypy and pytest to the minor series you tested with, for example ruff>=0.17,<0.18. Read the versions from the installed tools.
A4. Catalogue schema. Reject unknown keys. Add an optional text field spec_note. Allow only these categories: contig-naming, header, ordering, reference-agreement, representation, genotype, encoding. The file name must be <id>-<slug>.toml.
A5. docs/METHOD.md. Add three definitions.
  - spec_validity describes the file on its own under the VCF 4.2 text, without the paired reference.
  - repairable "yes" means the clean base can be recovered exactly from the defect file and the reference, given the defect as described. "no" means information was lost.
  - Comparing a repaired file with the answer key: parse both files and compare records field by field. Treat the two alleles of an unphased genotype as an unordered pair, so 0/1 equals 1/0. Compare headers separately.
A6. AGENTS.md. Add three rules. Start every task from an up-to-date main. After each push, wait for the hosted checks with the GitHub CLI and report each job. Tests for a defect must not reuse the injector's code.

PART B: the defect framework
B1. Layout. Catalogue entries in catalogue/defects/<id>-<slug>.toml. Corpus files in corpus/defects/<id>-<slug>.vcf. Injectors in src/vcf_gauntlet/defects/, one function per defect, registered by ID.
B2. An injector is a pure function. It takes the bytes of the clean base and the reference sequences, and returns the bytes of the defect file. It reads no clock, no environment and no file. Every choice follows a fixed rule that the catalogue summary states.
B3. "vcf-gauntlet build" writes the base files and every defect file. "vcf-gauntlet verify" checks them all. The manifest lists every file and sets defect_id for defect files.
B4. One-to-one test. Every catalogue entry has exactly one injector, one corpus file and one manifest row, and the reverse holds.
B5. Single-defect tests. For each defect, a test states in literal terms what may differ from the clean base and proves that nothing else differs. Put the comparison helper under tests/. It must not import vcf_gauntlet.defects. The expected differences are given below.
B6. docs/CATALOGUE.md. A table of ID, title, category, spec_validity and repairable, written by a new command "vcf-gauntlet catalogue --out FILE". A test fails if the committed file is stale. Link it from the README.
B7. Update README.md and docs/ROADMAP.md. Add an Unreleased section to CHANGELOG.md. Do not change the version number.

THE FIRST EIGHT DEFECTS
Use these catalogue values exactly. added_in is "0.1" for all. Add no claim about any tool.
SPEC = https://samtools.github.io/hts-specs/VCFv4.2.pdf
TEX = https://github.com/samtools/hts-specs/blob/510c107ba89aa13113818c9e4fa3071283cb7f7b/VCFv4.2.tex
UNSORTED = https://github.com/samtools/hts-specs/blob/510c107ba89aa13113818c9e4fa3071283cb7f7b/test/vcf/4.2/failed/failed_body_unsorted_000.vcf

VG001 contig-names-unprefixed
title: Contig names without the chr prefix
category: contig-naming. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC
summary: Every contig is renamed in the ##contig lines and in the CHROM column: chr1 to 1, chr2 to 2, chr3 to 3, chrX to X and chrM to MT. The paired reference keeps the chr names.
spec_note: The file is consistent on its own. The mismatch exists only against the paired reference.
Expected difference: the five ##contig lines differ in ID only. CHROM differs in every record. Nothing else differs.

VG002 contig-lines-missing
title: No ##contig lines in the header
category: header. spec_validity: valid. needs_reference: false. repairable: yes. sources: SPEC
summary: The five ##contig header lines are removed. The records are unchanged.
spec_note: VCF 4.2 section 1.2.7 recommends contig lines but does not require them.
Expected difference: the five ##contig lines are absent. Nothing else differs.

VG003 contig-order-mito-first
title: Mitochondrial contig first
category: ordering. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC, TEX
summary: The ##contig lines and the record blocks are both in the order chrM, chr1, chr2, chr3, chrX. Records inside each contig are unchanged. The paired reference lists chrM last.
spec_note: Each contig still forms one block and positions rise within it, as VCF 4.2 section 1.4.1 describes. That section states no order among contigs.
Expected difference: the same header lines and the same records, as sets. Only the order of the ##contig lines and of the contig blocks differs.

VG004 positions-unsorted
title: Two neighbouring records out of order
category: ordering. spec_validity: invalid. needs_reference: false. repairable: yes. sources: SPEC, UNSORTED
summary: The first two records on chr2 are exchanged, so positions no longer rise within that contig.
spec_note: VCF 4.2 section 1.4.1 says positions are sorted in increasing order within each CHROM. The hts-specs test suite lists a non-sorted file under failed.
Expected difference: the same header. The same records, as a set. Exactly two adjacent records are exchanged.

VG005 ref-alt-swapped
title: REF and ALT exchanged at one site
category: reference-agreement. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC
summary: At the first biallelic SNV on chr3, REF and ALT are exchanged, and allele indexes 0 and 1 are exchanged in every genotype. The samples carry the same bases as in the clean base. REF no longer matches the reference. Heterozygous genotypes are written 0/1.
spec_note: The record is well formed on its own. REF disagrees with the paired reference.
Expected difference: one record differs, in REF, ALT and the sample columns only. With the canonical seed it must read chr3 117 with REF C, ALT G and genotypes 1/1 0/1 0/0.

VG006 ref-mismatch
title: REF matches neither the reference nor ALT
category: reference-agreement. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC
summary: At the first biallelic SNV on chrX, REF is replaced by a base that is neither the reference base nor the ALT base. Of the two candidates, the first in the order A, C, G, T is used. ALT and genotypes are unchanged.
spec_note: The record is well formed on its own. REF disagrees with the paired reference.
Expected difference: one record differs, in REF only. With the canonical seed it must read chrX 134 with REF A and ALT T.

VG007 indels-right-aligned
title: Repeat indels at their rightmost position
category: representation. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC, TEX
summary: Each of the three repeat indels is written at the rightmost equivalent position inside its repeat, with one anchor base. Applied to the reference, each record gives the same sequence as its clean base record.
spec_note: The VCF 4.2 text sets no rule for where an indel sits inside a repeat.
Expected difference: three records differ, in POS, REF and ALT only. They must read: chr1 1011 AA A, chr1 2516 A ACA, chr1 4012 CGTC C. A test applies each record to the reference and compares the result with the clean base record's result. Record order is unchanged.

VG008 crlf-line-endings
title: Windows line endings
category: encoding. spec_validity: unknown. needs_reference: false. repairable: yes. sources: SPEC, TEX
summary: Every line ends with a carriage return and a line feed instead of a line feed alone. Nothing else changes.
spec_note: The VCF 4.2 text does not mention line endings.
Expected difference: replacing every CR LF with LF gives the clean base byte for byte. Every line ends with CR LF.
Rule 2 asks for LF everywhere. VG008 is the one exception, because the line ending is its defect. Adjust the existing tests for that.

Do not add any tool adapter or any compression code in this task.

BEFORE YOU FINISH
Rebuild the corpus into corpus/. Run the five checks. Commit once on task-02-defects with the identity from rule 13. Push. Open a pull request against main. Wait for the hosted checks and report each job. Never report a check as passed unless you ran it or read its hosted result.

REPORT
Use the report format from AGENTS.md. Add the diff of corpus/base.vcf and a list of the corpus files with their sizes.
```
