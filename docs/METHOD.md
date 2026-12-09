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

Each table cell is an observation of one command or command sequence on one file with one tool version. The harness copies the input VCF, reference FASTA and FASTA index into a fresh work directory and runs each argument list without a shell. It repeats the operation in another fresh directory and requires both observations to agree before publication. [Operations](../tools/operations.toml)

**Status.** `exit0` means that every step exited with code zero. `nonzero` records a nonzero process exit, `signal` records termination by a signal, and `timeout` records a step exceeding its time limit (60 seconds by default). Execution stops at the first unsuccessful step. The observation includes its one-based step number. Signal exit codes are negative in the JSON and shown as positive signal numbers in the table.

**Output.** After a successful operation that sends a VCF to stdout, compare it first with the input (`equals_input`), then with the clean base (`equals_base`). A match requires the same records in order and the same ordered contig declarations by ID and length. Otherwise the output is `differs`. Operations with no VCF output and unsuccessful runs record `none`.

For each comparison, `identical` means exact record fields. `equivalent` means that the records match after allowing the two alleles of a diploid unphased GT to appear in either order. `different` covers every other record difference. The parser splits lines on LF only, retaining a CR in the final field. Other header metadata, such as command or date lines added by a tool, plays no part in this comparison.

`output_detail` records the output record count, both record comparisons, both contig comparisons and a SHA-256 digest of the ordered contig ID/length values and the raw records in the comparison. This digest preserves genotype spelling and CR bytes. The manifest and `input_sha256` identify the complete input file.

**Warned.** `warned` is true if any retained stderr or report line matches the operation's warning expression, including lines outside the excerpts. The default expression is `(?i)warning|\[W::`. The harness substitutes `{workdir}` for the temporary directory and drops only lines matching the operation's listed patterns. It saves the final three retained stderr lines and the first three retained report lines. The table appends `(w)` for this flag. These labels describe the invocation and carry no verdict on the tool.

The machine-readable results retain the input hash, command templates and version lines alongside each observation. The environment file identifies the harness version and operations-file hash. [Observations](../results/observations.jsonl) · [Environment](../results/environment.json) · [Package list](../results/conda-packages.txt)
