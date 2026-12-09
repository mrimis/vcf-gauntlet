# Results

## bcftools

| Corpus file | bcftools-norm | bcftools-sort | bcftools-view |
| --- | --- | --- | --- |
| base.vcf | same as input | same as input | same as input |
| VG001 | exit 255 | same as input | same as input |
| VG002 | exit 255 (w) | exit 255 (w) | same as input (w) |
| VG003 | same as input | same as input | same as input |
| VG004 | clean base | clean base | same as input |
| VG005 | exit 255 | same as input | same as input |
| VG006 | exit 255 | same as input | same as input |
| VG007 | clean base | same as input | same as input |
| VG008 | clean base | clean base | clean base |

## htslib

| Corpus file | htslib-bgzip-tabix |
| --- | --- |
| base.vcf | ok |
| VG001 | ok |
| VG002 | ok |
| VG003 | ok |
| VG004 | exit 1 |
| VG005 | ok |
| VG006 | ok |
| VG007 | ok |
| VG008 | ok |

## vcf_assembly_checker

| Corpus file | ebi-assembly-checker |
| --- | --- |
| base.vcf | ok |
| VG001 | exit 1 |
| VG002 | ok |
| VG003 | ok |
| VG004 | ok |
| VG005 | exit 1 |
| VG006 | exit 1 |
| VG007 | ok |
| VG008 | ok |

## vcf_validator

| Corpus file | ebi-vcf-validator |
| --- | --- |
| base.vcf | ok |
| VG001 | ok |
| VG002 | ok (w) |
| VG003 | ok |
| VG004 | exit 1 |
| VG005 | ok |
| VG006 | ok |
| VG007 | ok |
| VG008 | ok |

## vcftools

| Corpus file | vcftools-recode |
| --- | --- |
| base.vcf | same as input |
| VG001 | same as input |
| VG002 | same as input |
| VG003 | same as input |
| VG004 | same as input |
| VG005 | same as input |
| VG006 | same as input |
| VG007 | same as input |
| VG008 | clean base |

## Legend

The core fields are CHROM, POS, REF, ALT and each sample’s GT. Allele order within an unphased genotype is interchangeable.

* **same as input**: The output records and contig declarations match the input.
* **clean base**: The output matches the clean base.
* **as clean run**: The output matches this operation’s output on the clean base.
* **input variants**: The core fields of each record match the input in order.
* **clean variants**: The core fields of each record match the clean base in order.
* **differs**: The output meets none of the matching criteria.
* **ok**: The operation exited with code 0 and has no VCF output.
* **exit N**: A step exited with the nonzero code N.
* **signal N**: Signal N terminated a step.
* **timeout**: A step exceeded its time limit.
* **(w)**: A kept stderr or report line matched the operation’s warning pattern.

## Tool versions

* **bcftools**: bcftools 1.25
* **htslib**: tabix (htslib) 1.25
* **vcf_assembly_checker**: vcf-assembly-checker version 0.10.2
* **vcf_validator**: vcf_validator version 0.10.2
* **vcftools**: VCFtools (0.1.17)
