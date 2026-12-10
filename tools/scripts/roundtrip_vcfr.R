# Read a VCF with vcfR and write it back with vcfR. write.vcf always writes gzip, so the bytes are unpacked unchanged afterwards.
args <- commandArgs(trailingOnly = TRUE)
vcf <- vcfR::read.vcfR(args[1], verbose = FALSE)
packed <- tempfile(fileext = ".vcf.gz")
vcfR::write.vcf(vcf, file = packed)
source <- gzfile(packed, "rb")
target <- file(args[2], "wb")
repeat {
  chunk <- readBin(source, "raw", 65536L)
  if (length(chunk) == 0L) break
  writeBin(chunk, target)
}
close(source)
close(target)
