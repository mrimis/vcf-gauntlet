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
