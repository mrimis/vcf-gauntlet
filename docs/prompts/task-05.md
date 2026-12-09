```text
TASK 5: twelve more defects and one more operation

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-05.md, inside one fenced text block.

STEP 0: close Task 4
1. Re-run the two macOS jobs of the final pull request #4 run once more.
2. If they pass, squash-merge pull request #4 and delete its branch.
3. If GitHub again assigns no runner, with zero steps and no log, merge anyway. This is a reviewer waiver for pull request #4 only. Its grounds: the full local suite passed on macOS on the same commit, and every Linux and Windows job passed. Record the waiver in docs/DECISIONS.md with the run link.
4. If a macOS job runs and fails, stop and report.
5. Make your local main match origin/main. Create the branch task-05-defects from it.

PART A: hosted checks
A1. Keep both Python versions on Ubuntu and Windows. On macOS run only the newest Python. This halves the demand for Mac runners.
A2. Replace the no-runner rule in AGENTS.md with this one. A hosted macOS job that got no runner after one re-run may be waived when three things hold: it recorded zero steps, every other hosted job passed, and the five local checks passed on macOS on the same commit. Record each waiver in the pull request description. A job that ran and failed is never waived.

PART B: twelve defects, VG009 to VG020
Use these catalogue values exactly. added_in is "0.1" for all. Add no claim about any tool. Add "structure" to the allowed categories.
The reviewer built every file independently from the committed clean base. Your file must match the sha256 prefix given for it. If it does not, stop and report. Do not adjust a rule to reach a checksum.
SPEC and TEX are the two URLs from Task 2.
CONTIGUOUS = https://github.com/samtools/hts-specs/blob/510c107ba89aa13113818c9e4fa3071283cb7f7b/test/vcf/4.2/failed/failed_body_contiguous_000.vcf
DUPLICATED = https://github.com/samtools/hts-specs/blob/510c107ba89aa13113818c9e4fa3071283cb7f7b/test/vcf/4.2/failed/failed_body_duplicated_000.vcf

VG009 chrom-unprefixed-in-records
title: CHROM values without the chr prefix, header unchanged
category: contig-naming. spec_validity: valid. needs_reference: false. repairable: yes. sources: SPEC
summary: The CHROM column is renamed in every record: chr1 to 1, chr2 to 2, chr3 to 3, chrX to X and chrM to MT. The ##contig lines keep the chr names, so the records use contigs that the header does not list.
spec_note: VCF 4.2 section 1.2.7 does not require a contig line for every CHROM value.
Expected difference: CHROM differs in every record. Nothing else differs.
sha256 starts 102513441e5ad571

VG010 contig-lengths-mismatch
title: Contig lengths that disagree with the reference
category: header. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC
summary: Every ##contig line declares a length 1000 larger than the paired reference: 7000, 6000, 5000, 4000 and 2000. The records are unchanged.
spec_note: The file is consistent on its own. The lengths disagree only with the paired reference.
Expected difference: the five ##contig lines differ in length only.
sha256 starts db5652b907786c0e

VG011 info-undeclared
title: INFO key used but not declared
category: header. spec_validity: valid. needs_reference: false. repairable: no. sources: SPEC
summary: The ##INFO line that declares DP is removed. Every record still carries DP. The removed description cannot be rebuilt from the file or the reference.
spec_note: VCF 4.2 section 1.2 strongly encourages INFO declarations but calls them optional.
Expected difference: one header line is absent. Nothing else differs.
sha256 starts b39237d05ba02c11

VG012 contig-blocks-interleaved
title: One contig split into two blocks
category: ordering. spec_validity: invalid. needs_reference: false. repairable: yes. sources: SPEC, CONTIGUOUS
summary: The last record on chr1 is moved to directly after the first record on chr2. Positions still rise within each contig, but the chr1 records no longer form one block.
spec_note: VCF 4.2 section 1.4.1 says all entries for a CHROM should form a contiguous block. The hts-specs test suite lists a non-contiguous file under failed.
Expected difference: the same header and the same records as a set. One record moved: chr1 5508 sits directly after chr2 122.
sha256 starts 743a1f931111cce6

VG013 duplicate-record
title: One record written twice
category: structure. spec_validity: invalid. needs_reference: false. repairable: yes. sources: SPEC, DUPLICATED
summary: The first record on chr3 appears twice in a row. The file has 61 records.
spec_note: The 4.2 text permits several records at one POS and does not mention duplicate records. The hts-specs test suite lists a duplicated variant under failed.
Expected difference: one extra line, identical to the line before it. Removing it gives the clean base byte for byte.
sha256 starts dac6d3bb60c4680a

VG014 ref-alt-strand-flipped
title: REF and ALT on the opposite strand at one site
category: reference-agreement. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC
summary: At the first biallelic SNV on chr2 whose two alleles are not a complementary pair, REF and ALT are each replaced by the complementary base. Genotypes are unchanged. REF no longer matches the reference.
spec_note: The record is well formed on its own. REF disagrees with the paired reference.
Expected difference: one record differs, in REF and ALT only. It must read chr2 122 with REF G and ALT A.
sha256 starts d9638b9a66696994

VG015 positions-zero-based
title: Positions one too small on one contig
category: reference-agreement. spec_validity: valid. needs_reference: true. repairable: yes. sources: SPEC
summary: Every record on chr3 has POS smaller by one, as if positions were counted from zero. REF and ALT are unchanged.
spec_note: The records are well formed on their own. The positions disagree with the paired reference.
Expected difference: POS differs in the eleven chr3 records, each smaller by one: 116, 491, 842, 1026, 1198, 1547, 1908, 2288, 2641, 2999, 3356. Nothing else differs.
sha256 starts 1ff062222cb74811

VG016 multiallelic-split-ref
title: Multi-allelic sites split, other alleles written as reference
category: representation. spec_validity: valid. needs_reference: false. repairable: yes. sources: SPEC
summary: Each multi-allelic site is written as one record per ALT allele, in ALT order, at the same POS. In each record the allele index of that ALT becomes 1 and every other allele index becomes 0. The order of the two alleles in a genotype is kept.
spec_note: VCF 4.2 section 1.4.1 permits several records with the same POS.
Expected difference: 62 records. chr1 292 becomes A G with 0/1 1/0 0/0, then A T with 0/0 0/1 0/0. chr2 2103 becomes C G with 0/0 0/0 0/1, then C T with 0/0 1/1 0/0. All other columns are copied.
sha256 starts cf33f259e6522c0e

VG017 multiallelic-split-missing
title: Multi-allelic sites split, other alleles written as missing
category: representation. spec_validity: valid. needs_reference: false. repairable: yes. sources: SPEC
summary: Each multi-allelic site is written as one record per ALT allele, in ALT order, at the same POS. In each record the allele index of that ALT becomes 1, index 0 stays 0 and every other ALT index becomes a dot. The order of the two alleles in a genotype is kept.
spec_note: VCF 4.2 section 1.4.1 permits several records with the same POS. Section 1.4.2 writes a missing allele as a dot.
Expected difference: 62 records. chr1 292 becomes A G with 0/1 1/. 0/0, then A T with 0/. ./1 0/0. chr2 2103 becomes C G with 0/0 ./. 0/1, then C T with 0/0 1/1 0/. All other columns are copied.
sha256 starts dec8333fe6d150cb

VG018 indel-padded
title: Insertion with a redundant trailing base
category: representation. spec_validity: valid. needs_reference: false. repairable: yes. sources: SPEC, TEX
summary: At the first insertion on chr2, the reference base that follows the anchor is appended to both REF and ALT. The edited sequence is the same as in the clean base.
spec_note: VCF 4.2 section 1.4.1 requires the base before an insertion or deletion. It states no rule against further shared bases.
Expected difference: one record differs, in REF and ALT only. It must read chr2 1024 with REF CT and ALT CAT.
sha256 starts 4f4e75d8b2277c95

VG019 alleles-lowercase
title: Lower-case bases at one site
category: representation. spec_validity: valid. needs_reference: false. repairable: yes. sources: SPEC
summary: At the first biallelic SNV on chr1, REF and ALT are written in lower case.
spec_note: VCF 4.2 section 1.4.1 says REF and ALT bases are case insensitive.
Expected difference: one record differs, in REF and ALT only. It must read chr1 127 with REF a and ALT c.
sha256 starts b299c7cd2a853a6d

VG020 no-final-newline
title: No line feed after the last record
category: encoding. spec_validity: unknown. needs_reference: false. repairable: yes. sources: SPEC, TEX
summary: The final line feed is removed, so the file ends directly after the last genotype.
spec_note: The VCF 4.2 text does not say whether the last line must end with a line feed.
Expected difference: appending one LF gives the clean base byte for byte.
sha256 starts 2512c31b1c0e1f7a

Each defect needs its injector, its catalogue entry, its corpus file and a single-defect test, as in Task 2. Rule 2 asks for a final LF everywhere. VG020 is the exception.

PART C: one more operation
bcftools-norm-join: bcftools norm -m +any {input}. Output stdout. tool = "bcftools". The reviewer ran it with bcftools 1.25.

PART D: results and documents
D1. Rebuild the corpus. Regenerate docs/CATALOGUE.md.
D2. Publish the results by the same bootstrap as before: 21 VCFs and 15 operations give 315 observations. All fifteen operations must end with status exit0 on the clean base. If one does not, stop and report.
D3. Regenerate docs/RESULTS.md. Update README.md, docs/ROADMAP.md and CHANGELOG.md. Add no interpretation of any result.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main.

REPORT
Use the report format from AGENTS.md. Add the full sha256 of each new defect file. Do not paste the results tables. The reviewer reads them from the repository.
```
