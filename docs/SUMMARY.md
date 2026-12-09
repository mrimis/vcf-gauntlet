# Observation summary

Each row counts operations on one defect file. Non-zero exit includes nonzero exits, signals and timeouts. Other output includes as clean run, input variants, clean variants and differs.

| ID | Title | Category | spec_validity | Non-zero exit | Same as input | Clean base | Other output | Exit zero without VCF output |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| VG001 | Contig names without the chr prefix | contig-naming | valid | 5 | 6 | 0 | 1 | 3 |
| VG002 | No ##contig lines in the header | header | valid | 4 | 3 | 2 | 1 | 5 |
| VG003 | Mitochondrial contig first | ordering | valid | 1 | 7 | 0 | 2 | 5 |
| VG004 | Two neighbouring records out of order | ordering | invalid | 3 | 4 | 5 | 1 | 2 |
| VG005 | REF and ALT exchanged at one site | reference-agreement | valid | 3 | 8 | 0 | 1 | 3 |
| VG006 | REF matches neither the reference nor ALT | reference-agreement | valid | 3 | 8 | 0 | 1 | 3 |
| VG007 | Repeat indels at their rightmost position | representation | valid | 0 | 8 | 1 | 1 | 5 |
| VG008 | Windows line endings | encoding | unknown | 0 | 0 | 9 | 1 | 5 |
| VG009 | CHROM values without the chr prefix, header unchanged | contig-naming | valid | 7 | 4 | 0 | 1 | 3 |
| VG010 | Contig lengths that disagree with the reference | header | valid | 3 | 7 | 0 | 1 | 4 |
| VG011 | INFO key used but not declared | header | valid | 6 | 3 | 0 | 1 | 5 |
| VG012 | One contig split into two blocks | ordering | invalid | 4 | 7 | 2 | 0 | 2 |
| VG013 | One record written twice | structure | invalid | 1 | 8 | 0 | 2 | 4 |
| VG014 | REF and ALT on the opposite strand at one site | reference-agreement | valid | 3 | 8 | 0 | 1 | 3 |
| VG015 | Positions one too small on one contig | reference-agreement | valid | 3 | 8 | 0 | 1 | 3 |
| VG016 | Multi-allelic sites split, other alleles written as reference | representation | valid | 0 | 8 | 1 | 1 | 5 |
| VG017 | Multi-allelic sites split, other alleles written as missing | representation | valid | 1 | 8 | 1 | 0 | 5 |
| VG018 | Insertion with a redundant trailing base | representation | valid | 0 | 8 | 1 | 1 | 5 |
| VG019 | Lower-case bases at one site | representation | valid | 0 | 6 | 3 | 1 | 5 |
| VG020 | No line feed after the last record | encoding | unknown | 0 | 9 | 0 | 1 | 5 |
