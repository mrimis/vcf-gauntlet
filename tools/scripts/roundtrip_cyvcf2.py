import sys
from cyvcf2 import VCF, Writer
source = VCF(sys.argv[1])
out = Writer("-", source)
for variant in source:
    out.write_record(variant)
out.close()
source.close()
