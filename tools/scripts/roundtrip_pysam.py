import sys
import pysam
with pysam.VariantFile(sys.argv[1]) as source, pysam.VariantFile("-", "w", header=source.header) as out:
    for record in source:
        out.write(record)
