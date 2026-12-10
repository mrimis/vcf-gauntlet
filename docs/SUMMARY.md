# Observation summary

Each row counts operations on one defect file. Non-zero exit includes nonzero exits, signals and timeouts. Other output includes as clean run, input variants, clean variants and differs.

| ID | Title | Category | spec_validity | Non-zero exit | Same as input | Clean base | Other output | Exit zero without VCF output |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VG001 | Contig names without the chr prefix | contig-naming | valid | 5 | 7 | 0 | 1 | 4 |
| VG002 | No ##contig lines in the header | header | valid | 4 | 4 | 2 | 1 | 6 |
| VG003 | Mitochondrial contig first | ordering | valid | 1 | 8 | 0 | 2 | 6 |
| VG004 | Two neighbouring records out of order | ordering | invalid | 3 | 5 | 5 | 1 | 3 |
| VG005 | REF and ALT exchanged at one site | reference-agreement | valid | 3 | 9 | 0 | 1 | 4 |
| VG006 | REF matches neither the reference nor ALT | reference-agreement | valid | 3 | 9 | 0 | 1 | 4 |
| VG007 | Repeat indels at their rightmost position | representation | valid | 0 | 9 | 1 | 1 | 6 |
| VG008 | Windows line endings | encoding | unknown | 0 | 0 | 10 | 1 | 6 |
| VG009 | CHROM values without the chr prefix, header unchanged | contig-naming | valid | 7 | 5 | 0 | 1 | 4 |
| VG010 | Contig lengths that disagree with the reference | header | valid | 3 | 8 | 0 | 1 | 5 |
| VG011 | INFO key used but not declared | header | valid | 6 | 4 | 0 | 1 | 6 |
| VG012 | One contig split into two blocks | ordering | invalid | 4 | 8 | 2 | 0 | 3 |
| VG013 | One record written twice | structure | invalid | 1 | 9 | 0 | 2 | 5 |
| VG014 | REF and ALT on the opposite strand at one site | reference-agreement | valid | 3 | 9 | 0 | 1 | 4 |
| VG015 | Positions one too small on one contig | reference-agreement | valid | 3 | 9 | 0 | 1 | 4 |
| VG016 | Multi-allelic sites split, other alleles written as reference | representation | valid | 0 | 9 | 1 | 1 | 6 |
| VG017 | Multi-allelic sites split, other alleles written as missing | representation | valid | 1 | 9 | 1 | 0 | 6 |
| VG018 | Insertion with a redundant trailing base | representation | valid | 0 | 9 | 1 | 1 | 6 |
| VG019 | Lower-case bases at one site | representation | valid | 0 | 7 | 3 | 1 | 6 |
| VG020 | No line feed after the last record | encoding | unknown | 0 | 9 | 0 | 2 | 6 |
| VG021 | Genotypes written as dates | values | invalid | 8 | 3 | 0 | 2 | 4 |
| VG022 | Genotype with an allele number that the record does not have | values | invalid | 3 | 10 | 0 | 0 | 4 |
| VG023 | INFO field with another number of values than declared | values | invalid | 1 | 10 | 0 | 1 | 5 |
