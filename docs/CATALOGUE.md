# Defect catalogue

| ID | Title | Category | spec_validity | repairable |
| --- | --- | --- | --- | --- |
| VG001 | Contig names without the chr prefix | contig-naming | valid | yes |
| VG002 | No ##contig lines in the header | header | valid | yes |
| VG003 | Mitochondrial contig first | ordering | valid | yes |
| VG004 | Two neighbouring records out of order | ordering | invalid | yes |
| VG005 | REF and ALT exchanged at one site | reference-agreement | valid | yes |
| VG006 | REF matches neither the reference nor ALT | reference-agreement | valid | yes |
| VG007 | Repeat indels at their rightmost position | representation | valid | yes |
| VG008 | Windows line endings | encoding | unknown | yes |
| VG009 | CHROM values without the chr prefix, header unchanged | contig-naming | valid | yes |
| VG010 | Contig lengths that disagree with the reference | header | valid | yes |
| VG011 | INFO key used but not declared | header | valid | no |
| VG012 | One contig split into two blocks | ordering | invalid | yes |
| VG013 | One record written twice | structure | invalid | yes |
| VG014 | REF and ALT on the opposite strand at one site | reference-agreement | valid | yes |
| VG015 | Positions one too small on one contig | reference-agreement | valid | yes |
| VG016 | Multi-allelic sites split, other alleles written as reference | representation | valid | yes |
| VG017 | Multi-allelic sites split, other alleles written as missing | representation | valid | yes |
| VG018 | Insertion with a redundant trailing base | representation | valid | yes |
| VG019 | Lower-case bases at one site | representation | valid | yes |
| VG020 | No line feed after the last record | encoding | unknown | yes |
| VG021 | Genotypes written as dates | values | invalid | yes |
| VG022 | Genotype with an allele number that the record does not have | values | invalid | no |
| VG023 | INFO field with another number of values than declared | values | invalid | yes |
