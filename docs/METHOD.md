# Method

## One defect per file

Start each case from the generated clean base. Its catalogue entry names the one condition being changed and the injector makes that change. A single defect can affect several lines. For example, a systematic contig rename can affect both its header declaration and every record on that contig. A test must identify exactly the permitted edits and compare all remaining content with the base. If a naming case also reorders records or changes genotypes, it fails that test.

Each TOML file in `catalogue/defects/` uses these fields. The schema tests include a temporary example. [Catalogue validation tests](../tests/test_catalogue.py)

| Field | Meaning |
| --- | --- |
| `id`, `slug` | Permanent identifier beginning at `VG001` and a unique lowercase slug. |
| `title`, `category`, `summary` | Short name, kind of compatibility issue and description of the change. |
| `spec_validity` | `"valid"`, `"invalid"` or `"unknown"` describes the file on its own under the VCF 4.2 text, without the paired reference. |
| `spec_note` | Optional explanation of the entry's spec validity and the relevant source. |
| `needs_reference` | TOML boolean indicating whether evaluating the defect requires a reference. |
| `repairable` | `"yes"` means the defect file and reference contain enough information to recover the clean base exactly, given the described defect. `"no"` means information was lost. Use `"unknown"` when recovery has yet to be established. |
| `added_in` | Release in which the case first appeared, as a string. |
| `sources` | List of supporting URLs. Use an empty list when there are none. |

## The clean base is the answer key

The FASTA fixes the reference sequence and contig order. The VCF fixes the expected records, allele representation and sample calls. To check a repair, parse both VCFs and compare their headers separately. Compare records in order, field by field, including REF, ordered ALT alleles and each sample's genotype. Treat the two alleles of an unphased genotype as an unordered pair, so `0/1` equals `1/0`. Restoring only the number of records can hide a changed genotype or allele.

Three repeat indels provide alternative representations of the same edited sequence. Each clean record uses the leftmost representation and one anchor. The anchor sits immediately before the run and the inserted or deleted unit belongs to the repeat. This makes the answer key unambiguous even when moving the event within the run leaves the resulting sequence unchanged.

## Observing tools

The planned harness will record the tool, version, exact command, exit code, stderr tail and output hash for each input. An exit code describes how that invocation ended. A digest identifies its output bytes. Deciding whether a repair restored a particular allele or sample call requires comparing the output records with the answer key. The first results table will publish the observations. Output-correctness checks are scheduled for v0.4.
