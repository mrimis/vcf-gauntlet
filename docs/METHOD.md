# Method

## One defect per file

Start each case from the generated clean base. Its catalogue entry will name the one condition being changed and the injector will make that change. A single defect can affect several lines. For example, a systematic contig rename can affect both its header declaration and every record on that contig. A test must identify exactly the permitted edits and compare all remaining content with the base. If a case also reorders records or changes genotypes, it fails that test.

Each TOML file in `catalogue/defects/` uses these fields. The schema tests include a temporary example. [Catalogue validation tests](../tests/test_catalogue.py)

| Field | Meaning |
| --- | --- |
| `id`, `slug` | Permanent identifier beginning at `VG001` and a unique lowercase slug. |
| `title`, `category`, `summary` | Short name, kind of compatibility issue and description of the change. |
| `spec_validity` | `"valid"`, `"invalid"` or `"unknown"` for the file's relationship to the cited specification. |
| `needs_reference` | TOML boolean indicating whether evaluating the defect requires a reference. |
| `repairable` | `"yes"`, `"no"` or `"unknown"` for recovery of the clean base. |
| `added_in` | Release in which the case first appeared, as a string. |
| `sources` | List of supporting URLs. Use an empty list when there are none. |

## The clean base is the answer key

The FASTA fixes the reference sequence and contig order. The VCF fixes the expected records, allele representation and sample calls. For a repairable case, compare every repaired record with the corresponding base record in order, including the REF, ordered ALT alleles and all sample fields. Restoring only the number of records can hide a changed genotype or allele. Record repairability explicitly in the catalogue when the original records cannot be recovered or the answer is unknown.

Three repeat indels provide alternative representations of the same edited sequence. Each clean record uses the leftmost representation and one anchor. The anchor sits immediately before the run and the inserted or deleted unit belongs to the repeat. This makes the answer key unambiguous even when moving the event within the run leaves the resulting sequence unchanged.

## Observing tools

The planned harness will record the tool, version, exact command, exit code, stderr tail and output hash for each input. An exit code describes how that invocation ended. A digest identifies its output bytes. Deciding whether a repair restored a particular allele or sample call requires comparing the output records with the answer key. The first results table will publish the observations. Output-correctness checks are scheduled for v0.4.
