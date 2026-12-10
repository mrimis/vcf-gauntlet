"""Deterministic synthetic test data for VCF interoperability."""

import re

__version__ = "0.3.0.dev0"
LATEST_RELEASE = "v0.2.0"
CITED_VERSION = (
    LATEST_RELEASE.removeprefix("v")
    if re.search(r"\.dev[0-9]+\Z", __version__)
    else __version__
)
CONCEPT_DOI = "10.5281/zenodo.25027971"
CITATION_URL = f"https://doi.org/{CONCEPT_DOI}"
CITATION_AUTHOR = "Mrinal Mishra"
CITATION_TITLE = "vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour"
