# Results

## bcftools

| Corpus file | bcftools-norm | bcftools-norm-join | bcftools-sort | bcftools-view |
| --- | --- | --- | --- | --- |
| base.vcf | same as input | same as input | same as input | same as input |
| VG001 | exit 255 | same as input | same as input | same as input |
| VG002 | exit 255 (w) | exit 255 (w) | exit 255 (w) | same as input (w) |
| VG003 | same as input | same as input | same as input | same as input |
| VG004 | clean base | clean base | clean base | same as input |
| VG005 | exit 255 | same as input | same as input | same as input |
| VG006 | exit 255 | same as input | same as input | same as input |
| VG007 | clean base | same as input | same as input | same as input |
| VG008 | clean base | clean base | clean base | clean base |
| VG009 | exit 255 (w) | exit 255 (w) | exit 255 (w) | same as input (w) |
| VG010 | same as input | same as input | same as input | same as input |
| VG011 | exit 255 (w) | exit 255 (w) | exit 255 (w) | same as input (w) |
| VG012 | same as input | same as input | clean base | same as input |
| VG013 | same as input | differs | same as input | same as input |
| VG014 | exit 255 | same as input | same as input | same as input |
| VG015 | exit 255 | same as input | same as input | same as input |
| VG016 | same as input | clean base | same as input | same as input |
| VG017 | same as input | clean base | same as input | same as input |
| VG018 | clean base | same as input | same as input | same as input |
| VG019 | same as input | same as input | same as input | same as input |
| VG020 | same as input | same as input | same as input | same as input |
| VG021 | exit 255 | exit 255 | exit 255 | exit 8 |
| VG022 | same as input | same as input | same as input | same as input |
| VG023 | same as input | same as input | same as input | same as input |

## cyvcf2

| Corpus file | cyvcf2-roundtrip |
| --- | --- |
| base.vcf | same as input |
| VG001 | same as input |
| VG002 | same as input (w) |
| VG003 | same as input |
| VG004 | same as input |
| VG005 | same as input |
| VG006 | same as input |
| VG007 | same as input |
| VG008 | clean base |
| VG009 | same as input (w) |
| VG010 | same as input |
| VG011 | exit 1 (w) |
| VG012 | same as input |
| VG013 | same as input |
| VG014 | same as input |
| VG015 | same as input |
| VG016 | same as input |
| VG017 | same as input |
| VG018 | same as input |
| VG019 | same as input |
| VG020 | same as input |
| VG021 | exit 1 |
| VG022 | same as input |
| VG023 | same as input |

## gatk

| Corpus file | gatk-index | gatk-select | gatk-sortvcf | gatk-validate |
| --- | --- | --- | --- | --- |
| base.vcf | ok | same as input | same as input | ok |
| VG001 | ok | exit 2 | exit 3 | exit 2 |
| VG002 | ok | clean base | clean base | ok |
| VG003 | ok | input variants | exit 3 | ok |
| VG004 | exit 2 | clean base | clean base | ok |
| VG005 | ok | same as input | same as input | exit 2 |
| VG006 | ok | same as input | same as input | exit 2 |
| VG007 | ok | same as input | same as input | ok |
| VG008 | ok | clean base | clean base | ok |
| VG009 | ok | same as input | exit 3 | exit 2 |
| VG010 | ok | exit 2 | exit 3 | exit 2 |
| VG011 | ok | same as input | exit 3 | ok |
| VG012 | exit 2 | same as input | clean base | ok |
| VG013 | ok | same as input | same as input | ok |
| VG014 | ok | same as input | same as input | exit 2 |
| VG015 | ok | same as input | same as input | exit 2 |
| VG016 | ok | same as input | same as input | ok |
| VG017 | ok | same as input | same as input | ok |
| VG018 | ok | same as input | same as input | ok |
| VG019 | ok | clean base | clean base | ok |
| VG020 | ok | same as input | same as input | ok |
| VG021 | ok | same as input | same as input | exit 2 |
| VG022 | ok | same as input | same as input | exit 2 |
| VG023 | ok | same as input | same as input | ok |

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
| VG009 | ok |
| VG010 | ok |
| VG011 | ok |
| VG012 | exit 1 |
| VG013 | ok |
| VG014 | ok |
| VG015 | ok |
| VG016 | ok |
| VG017 | ok |
| VG018 | ok |
| VG019 | ok |
| VG020 | ok |
| VG021 | ok |
| VG022 | ok |
| VG023 | ok |

## plink2

| Corpus file | plink2-export |
| --- | --- |
| base.vcf | differs |
| VG001 | as clean run |
| VG002 | differs |
| VG003 | differs |
| VG004 | differs |
| VG005 | differs |
| VG006 | differs |
| VG007 | differs |
| VG008 | as clean run |
| VG009 | as clean run |
| VG010 | differs |
| VG011 | differs |
| VG012 | exit 6 |
| VG013 | differs |
| VG014 | differs |
| VG015 | differs |
| VG016 | differs |
| VG017 | exit 6 |
| VG018 | differs |
| VG019 | differs |
| VG020 | as clean run |
| VG021 | differs |
| VG022 | exit 6 |
| VG023 | differs |

## pysam

| Corpus file | pysam-roundtrip |
| --- | --- |
| base.vcf | same as input |
| VG001 | same as input |
| VG002 | exit 1 (w) |
| VG003 | same as input |
| VG004 | same as input |
| VG005 | same as input |
| VG006 | same as input |
| VG007 | same as input |
| VG008 | clean base |
| VG009 | exit 1 (w) |
| VG010 | same as input |
| VG011 | exit 1 (w) |
| VG012 | same as input |
| VG013 | same as input |
| VG014 | same as input |
| VG015 | same as input |
| VG016 | same as input |
| VG017 | same as input |
| VG018 | same as input |
| VG019 | same as input |
| VG020 | same as input |
| VG021 | exit 1 |
| VG022 | same as input |
| VG023 | same as input |

## scikit-allel

| Corpus file | scikit-allel-read |
| --- | --- |
| base.vcf | ok |
| VG001 | ok |
| VG002 | ok |
| VG003 | ok |
| VG004 | ok |
| VG005 | ok |
| VG006 | ok |
| VG007 | ok |
| VG008 | ok |
| VG009 | ok |
| VG010 | ok |
| VG011 | ok |
| VG012 | ok |
| VG013 | ok |
| VG014 | ok |
| VG015 | ok |
| VG016 | ok |
| VG017 | ok |
| VG018 | ok |
| VG019 | ok |
| VG020 | ok |
| VG021 | ok (w) |
| VG022 | ok |
| VG023 | ok |

## vcfR

| Corpus file | vcfr-roundtrip |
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
| VG009 | same as input |
| VG010 | same as input |
| VG011 | same as input |
| VG012 | same as input |
| VG013 | same as input |
| VG014 | same as input |
| VG015 | same as input |
| VG016 | same as input |
| VG017 | same as input |
| VG018 | same as input |
| VG019 | same as input |
| VG020 | differs |
| VG021 | same as input |
| VG022 | same as input |
| VG023 | same as input |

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
| VG009 | exit 1 |
| VG010 | ok |
| VG011 | ok |
| VG012 | ok |
| VG013 | ok |
| VG014 | exit 1 |
| VG015 | exit 1 |
| VG016 | ok |
| VG017 | ok |
| VG018 | ok |
| VG019 | ok |
| VG020 | ok |
| VG021 | ok |
| VG022 | ok |
| VG023 | ok |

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
| VG009 | ok (w) |
| VG010 | ok |
| VG011 | ok (w) |
| VG012 | exit 1 |
| VG013 | exit 1 |
| VG014 | ok |
| VG015 | ok |
| VG016 | ok |
| VG017 | ok |
| VG018 | ok |
| VG019 | ok |
| VG020 | ok |
| VG021 | exit 1 |
| VG022 | exit 1 |
| VG023 | exit 1 |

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
| VG009 | same as input |
| VG010 | same as input |
| VG011 | same as input |
| VG012 | same as input |
| VG013 | same as input |
| VG014 | same as input |
| VG015 | same as input |
| VG016 | same as input |
| VG017 | same as input |
| VG018 | same as input |
| VG019 | clean base |
| VG020 | same as input |
| VG021 | differs |
| VG022 | same as input |
| VG023 | same as input |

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
* **cyvcf2**: cyvcf2 0.35.0
* **gatk**: The Genome Analysis Toolkit (GATK) v4.6.2.0
* **htslib**: tabix (htslib) 1.25
* **plink2**: PLINK v2.0.0-b.1.4 64-bit (7 Nov 2026)
* **pysam**: pysam 0.24.1
* **scikit-allel**: scikit-allel 1.3.13
* **vcfR**: vcfR 1.16.0 (R version 4.5.3 (2026-03-11))
* **vcf_assembly_checker**: vcf-assembly-checker version 0.10.2
* **vcf_validator**: vcf_validator version 0.10.2
* **vcftools**: VCFtools (0.1.17)
