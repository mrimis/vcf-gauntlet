# Results

| Corpus file | bcftools-norm | bcftools-sort | bcftools-view | ebi-assembly-checker | ebi-vcf-validator | htslib-bgzip-tabix | vcftools-recode |
| --- | --- | --- | --- | --- | --- | --- | --- |
| base.vcf | same as input | same as input | same as input | ok | ok | ok | same as input |
| VG001 | exit 255 | same as input | same as input | exit 1 | ok | ok | same as input |
| VG002 | exit 255 (w) | exit 255 (w) | same as input (w) | ok | ok (w) | ok | same as input |
| VG003 | same as input | same as input | same as input | ok | ok | ok | same as input |
| VG004 | clean base | clean base | same as input | ok | exit 1 | exit 1 | same as input |
| VG005 | exit 255 | same as input | same as input | exit 1 | ok | ok | same as input |
| VG006 | exit 255 | same as input | same as input | exit 1 | ok | ok | same as input |
| VG007 | clean base | same as input | same as input | ok | ok | ok | same as input |
| VG008 | clean base | clean base | clean base | ok | ok | ok | clean base |

## Legend

- **same as input** — The output records and contig declarations match the input.
- **clean base** — The output matches the clean base after differing from the input.
- **differs** — The output differs from both the input and the clean base.
- **ok** — The operation exited with code 0 and has no VCF output.
- **exit N** — A step exited with the nonzero code N.
- **signal N** — Signal N terminated a step.
- **timeout** — A step exceeded its time limit.
- **(w)** — A kept stderr or report line matched the operation’s warning pattern.

## Tool versions

| Tool | Version line |
| --- | --- |
| bcftools | bcftools 1.25 |
| htslib | tabix (htslib) 1.25 |
| vcf_assembly_checker | vcf-assembly-checker version 0.10.2 |
| vcf_validator | vcf_validator version 0.10.2 |
| vcftools | VCFtools (0.1.17) |
