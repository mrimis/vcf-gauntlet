import sys

import allel

callset = allel.read_vcf(sys.argv[1], fields="*")
with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as report:
    if callset is None:
        report.write("read_vcf returned None\n")
    else:
        names = " ".join(repr(str(name))[1:-1] for name in callset["samples"])
        report.write(f"variants {len(callset['variants/POS'])}\n")
        report.write(f"samples {names}\n")
        report.write("fields " + " ".join(sorted(callset)) + "\n")
