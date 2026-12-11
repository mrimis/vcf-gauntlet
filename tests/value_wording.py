"""Expected catalogue wording for genotype and INFO value findings."""

VALUE_CHECKS = {
    "VG021": "A sample column starts with a day and a month name, such as 1-Jan, where a genotype belongs. Only records whose FORMAT starts with GT are read.",
    "VG022": "A genotype holds an allele number larger than the number of ALT alleles in its record. Only records whose FORMAT starts with GT are read. A record whose ALT is a dot is skipped.",
    "VG023": "An INFO field holds another number of values than its ##INFO line declares. The check reads fields declared with Type Integer or Float and with Number as a whole number, A or R. A value that is a single dot is skipped. So are A and R at a record whose ALT is a dot.",
}

VALUE_FIXES = {
    "VG021": "The fixer leaves this defect alone. A date does not say for certain which genotype it replaced.",
    "VG022": "The fixer leaves this defect alone. The file does not say which allele was meant.",
    "VG023": "The fixer leaves this defect alone. The file does not say which values are right.",
}
