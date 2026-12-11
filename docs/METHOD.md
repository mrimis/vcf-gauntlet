# Method

## One defect per file

Start each case from the generated clean base. Its catalogue entry names the one condition being changed and the injector makes that change. A single defect can affect several lines. For example, a systematic contig rename can affect both its header declaration and every record on that contig. A test must identify exactly the permitted edits and compare all remaining content with the base. If a naming case also reorders records or changes genotypes, it fails that test.

Each TOML file in `catalogue/defects/` uses these fields. The schema tests include a temporary example. [Catalogue validation tests](../tests/test_catalogue.py)

| Field | Meaning |
| --- | --- |
| `id`, `slug` | Permanent identifier beginning at `VG001` and a unique lowercase slug. |
| `title`, `category`, `summary` | Short name, kind of compatibility issue and description of the change. |
| `check` | Required text describing what the checker looks for in a VCF. |
| `fix` | Required text describing what the fixer does with this defect. |
| `spec_validity` | `"valid"`, `"invalid"` or `"unknown"` describes the file on its own under the VCF 4.2 text, without the paired reference. |
| `spec_note` | Optional explanation of the entry's spec validity and the relevant source. |
| `needs_reference` | TOML boolean indicating whether evaluating the defect requires a reference. |
| `repairable` | `"yes"` means the defect file and reference contain enough information to recover the clean base exactly, given the described defect. `"no"` means information was lost. Use `"unknown"` when recovery has yet to be established. |
| `added_in` | Release in which the case first appeared, as a string. |
| `sources` | List of supporting URLs. Use an empty list when there are none. |

## The clean base is the answer key

The FASTA fixes the reference sequence and contig order. The VCF fixes the expected records, allele representation and sample calls. To check a repair, parse both VCFs and compare their headers separately. Compare records in order, field by field, including REF, ordered ALT alleles and each sample's genotype. Treat the two alleles of an unphased genotype as an unordered pair, so `0/1` equals `1/0`. Restoring only the number of records can hide a changed genotype or allele.

Three repeat indels provide alternative representations of the same edited sequence. Each clean record uses the leftmost representation and one anchor. The anchor sits immediately before the run and the inserted or deleted unit belongs to the repeat. This makes the answer key unambiguous even when moving the event within the run leaves the resulting sequence unchanged.

## Support files

`reference.dict` lists the FASTA contigs in reference order. Each sequence entry gives its name (`SN`), length (`LN`) and the MD5 digest of its uppercase sequence bytes without line breaks (`M5`). `samples.psam` lists the synthetic sample IDs S1, S2 and S3 with PLINK sex code 2 (female). The generator checks that each female sample has diploid genotypes on chrX. Both support files have LF endings, a manifest hash and a null defect ID.

## Observing tools

Each table cell is an observation of one command or command sequence on one file with one tool version. The harness copies the case VCF to `input.vcf` and copies every non-VCF base payload listed in the manifest into the fresh work directory under its corpus name. It runs each argument list without a shell. The `{tools}` placeholder resolves to the directory containing the operations file. Each observation must agree across two independent executions. Hosted CI invokes the harness once, then compares the resulting JSONL and environment JSON with the committed files byte for byte. [Operations](../tools/operations.toml)

**Status.** `exit0` means that every step exited with code zero. `nonzero` records a nonzero process exit, `signal` records termination by a signal, and `timeout` records a step exceeding its time limit (60 seconds by default). Execution stops at the first unsuccessful step. The observation includes its one-based step number. Signal exit codes are negative in the JSON and shown as positive signal numbers in the table.

**Output.** After a successful operation, read the VCF from stdout or the configured file. If the expected file is missing, record `differs` and set `missing_output` to true. Unsuccessful operations and operations without a declared VCF output record `none`. For an available VCF, use the first matching class below.

| Class | Comparison |
| --- | --- |
| `equals_input` | Records are identical or equivalent to the input, and contig IDs, lengths and order match. |
| `equals_base` | The same full comparison matches the clean base. |
| `equals_clean_run` | For a defect file, the same full comparison matches this operation's own VCF output on the clean base. |
| `core_input` | The core of every output record matches the input, in order. |
| `core_base` | The core of every output record matches the clean base, in order. |
| `differs` | None of these comparisons matches. |

For each record comparison, `identical` means exact fields and `equivalent` allows the two alleles of a diploid unphased GT to appear in either order. The next comparison value, `core`, uses only CHROM, POS, REF, ALT and each sample's GT in sample order, treating an unphased diploid pair as unordered. Other columns, other FORMAT fields and contig lines play no part in a core comparison. Record counts and order must match. The remaining comparison value is `different`. The parser splits lines on LF only, retaining a CR in the final field.

`output_detail` records the output record count, the record and contig comparisons against the input, base and available clean run, and a SHA-256 digest of the ordered contig ID/length values and raw records. This digest preserves genotype spelling and CR bytes. The manifest and `input_sha256` identify the complete input file.

With `--require-clean-exit0`, the run log also lists the distinct CHROM values found in each successful clean VCF output, in the order they first appear.

**Warned.** The harness normalizes work-directory paths, applies optional `keep_lines` patterns to stderr, and removes stderr or report lines that match `drop_lines`. It tests all retained lines for warnings before applying the configured text substitutions. The default warning expression is `(?i)warning|\[W::`. The JSON stores the last three retained stderr lines and first three retained report lines. The table adds `(w)` if a retained line matched, including lines outside those excerpts. An optional `version_pattern` selects the first matching line from the version command's combined output.

The machine-readable results retain the input hash, command templates and version lines alongside each observation. The environment file identifies the harness version and operations-file hash. [Observations](../results/observations.jsonl) · [Environment](../results/environment.json) · [Main package list](../results/conda-packages.txt) · [R package list](../results/conda-packages-r.txt)

## Reading the overview picture

Each cell shows one observation. A `nonzero`, `signal` or `timeout` status belongs to **Non-zero exit**. For `exit0`, the output class determines the group.

| Output class | Group in the picture |
| --- | --- |
| `equals_input` | Same as input |
| `equals_base` | Clean base |
| `equals_clean_run`, `core_input`, `core_base`, `differs` | Other output |
| `none` | Exit zero without VCF output |

## Reproducing the results

The hosted tool job runs on `ubuntu-latest`. From the root of the checkout in a Bash shell initialized for micromamba, run the following commands.

```sh
micromamba create --yes --file tools/environment.yml
micromamba create --yes --name vcf-gauntlet-r --file tools/environment-r.yml
micromamba activate vcf-gauntlet
python -m pip install .
r_prefix=$(micromamba run --name vcf-gauntlet-r printenv CONDA_PREFIX)
vcf-gauntlet observe --operations tools/operations.toml --repairs tools/repairs.toml --env "r=$r_prefix" --corpus corpus --out observed --require-clean-exit0 --check results
vcf-gauntlet results --in observed --out observed/RESULTS.md
vcf-gauntlet repairs --in observed --out observed/REPAIRS.md
vcf-gauntlet summary --in observed --out observed/SUMMARY.md
vcf-gauntlet site --results observed --corpus corpus --out site
```

The observation command checks the clean base exit codes and compares the fresh observations, repairs and environment with the committed copies. Open `site/index.html` to browse the same run offline. [Hosted tool workflow](../.github/workflows/ci.yml)

## The checker

The checker reads one VCF and looks for the defects of the catalogue. Each defect page states what its check looks for. A finding says that the file shows the same kind of defect as a test file of the corpus. The tool results in a report are the recorded results for that test file. They are not a forecast for the checked file. A file without a finding can still have problems that the catalogue does not hold. At a single-base variant whose two alleles are complements of each other, a strand flip and an exchange look the same, and the checker counts the record for VG005. For VG021 and VG022 the checker reads the genotype of every sample. For VG023 it counts the values of the INFO fields whose type is Integer or Float.

## The fixer

The fixer applies a fix only for a defect that the checker found, so a file without a finding comes out with the same lines. It checks the file, applies the fixes and checks the result, at most three times, because one fix can uncover another defect. It changes line ends, the case of bases, contig names, ##contig lines and the order of records, and it drops a record line that is an exact copy of an earlier line at the same site. It changes no position, no allele and no genotype. It changes contig names in the ##contig lines and in the CHROM column and nowhere else, and it changes no name in a file with breakend alleles. It takes contig lengths from a reference only when a check compared at least one record with that reference and found none of VG005, VG006, VG014 and VG015. After each rewrite the fixer reads its output back and compares it with its input: the number of records, and a sum of the SHA-256 values of the record lines, which does not depend on their order. With the reference of the corpus, the fixer gives back the clean base byte for byte from 11 of the 23 defect files. Without a reference it does so from 7.

## Repairs with other tools

A repair is a command of another tool, or a short chain of commands. It is run twice on the clean base and twice on each defect file that it lists. Its output equals the clean base when the command exits zero, the records are identical or equivalent to those of the clean base, the contig lines are identical and the output ends with a line feed. The check does not compare the other header lines. A result for one file makes no promise for another file. The fixer of vcf-gauntlet is not recorded this way. Tests check it on every change.

## Rerun with your own tools

The command rerun builds the corpus in a temporary folder and runs the recorded commands with the programs on PATH, each command once on each test file. A tool counts as found when every program of its commands is on PATH and its version command ends with status 0 and prints a version line. A run has the recorded result when its status, its exit code, its failed step and its output class equal the recorded row. For a run with the recorded result the command also compares the SHA-256 of the contig lines and the records of the output, and the kept lines of the messages and of the report. The record was made on Linux. A rerun does not say which of two results is right.

## Look up a message

The command explain compares the lines that it is given with the lines of the message index. A recorded line that starts with a space or a tab is left out. Such a line belongs to a Python traceback and shows code. Each line is reduced to its form. White space is collapsed and the line is cut after 2,000 characters. Then the parts that change from file to file are replaced by a mark, in this order: file names, quoted texts without white space and round brackets, two alleles joined by >, a day with a month name, a name with a colon and a number, a contig name that starts with chr, a single base and a whole number. Digits at the end of a name are dropped. The words of the line, in lower case, and the marks between them make the form. Lines with the same form are one kind of line.

A line is matched in three ways, and the first that applies is reported. The same message: a recorded kind has the same form. A longer or shorter form: the words of one line stand in the words of the other as one unbroken run, and the shorter list has at least four words. A similar message: the score of the two word lists is 0.7 or more. The score is the ratio of difflib.SequenceMatcher from the Python standard library, with the words of the given line first. For the second and the third way the report gives up to three recorded kinds, the highest score first. A recorded kind that a tool printed for the clean file as well is reported without a list of test files. The command reads at most the last 10,000 lines of its input. A match says that the record holds such a line. It does not say what caused the line in another file.

## Many files and MultiQC

The command check-many runs the check of one file on each file that it is given, one after the other, with one reference for all. A file that cannot be read gets a row with the reason, and the run goes on. A row is named after its file. When two files have the same name, folder names are put in front of it, starting with the folder that holds the file, until the names differ. The output folder is built under a hidden name and gets its final name when everything is written. From that moment the folder stays, also when the report cannot be printed afterwards. It holds the table as summary.tsv and summary.json, the text report of check for each file and a table for MultiQC.

The table for MultiQC is a JSON file in the custom content format of MultiQC (https://docs.seqera.io/multiqc/custom_content/). It is a table with the id vcf_gauntlet, one row for each file and one column for each defect of the catalogue. check --multiqc writes the same kind of file for one VCF, and MultiQC joins files with the same id. The hosted workflow reads these files with MultiQC 1.35 and compares every row and every cell with what was written. MultiQC shortens the names of the rows unless it is run with --fullnames.

## The page in the browser

The page loads a module worker, the pinned Pyodide runtime and an archive of
the same Python package and data files used by the CLI. The worker mounts the
selected VCF, FASTA and index on its local filesystem. The demo downloads its
VCF, FASTA and index before the check starts. Each check or fix runs entirely
on the computer. After each run the worker removes its working files. The
reader can download the JSON report and the fixed VCF from the browser.
Before showing a new result, the page revokes the previous download links.
The page reuses its worker for files of every size. Pressing Stop terminates
the worker and starts a fresh one, which can fetch the program files again.

The runtime comes from [Pyodide 314.0.8 on npm](https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz).
The fetch script verifies the SHA-256 of the archive before extracting the
five files. It verifies each file against the pin before writing them. The
site builder verifies all five again before publishing the runtime. The
release pin lives in [pyodide.toml](../src/vcf_gauntlet/web/pyodide.toml).

| File | SHA-256 |
| --- | --- |
| `npm archive` | `9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb` |
| `pyodide.mjs` | `1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70` |
| `pyodide.asm.mjs` | `22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972` |
| `pyodide.asm.wasm` | `e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329` |
| `python_stdlib.zip` | `2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28` |
| `pyodide-lock.json` | `5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010` |

The checker page sets this Content Security Policy. It starts its worker from
a blob URL so the worker inherits the page’s policy. The blob contains a
single import of the site’s worker module. The page revokes the URL when the
worker is ready or its startup fails.

```text
default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'
```

The browser tests compare exit status, report text, JSON and repaired VCF bytes
with the command line. For a BGZF output the tests compare the unpacked text, because the compressed bytes depend on the zlib library of the Python that wrote them.
The server that serves the test site counts every request it receives and
records the method, path with query string, and body length. The tests allow
only GETs for the listed site files with an empty body and no query string.
Playwright pauses each request of the site before the browser sends it, and the tests read the page state at that moment. No request may be sent while the page works on a file. The server records when each request arrives. For a path with as many arrivals as paused requests and without a failed request, each arrival is one of the paused requests, so the page state decides. Every other arrival must not lie inside a run by its arrival time. The page and the server use two clocks, so an arrival time cannot place a request exactly at the start or at the end of a run. Some browsers report reads from
local blob URLs. The tests count those events separately and check that each
is a GET for a blob of the page’s origin with no body. The session covers the
three demo downloads, a file larger than 20 MB, Stop, and reuse of the checker
after Stop. The tests also check that earlier download URLs are revoked.

To test the content policy, the page and its worker each attempt two POSTs and
a WebSocket connection to a second local server. The page also attempts a
dynamic import from that server. Playwright runs each attempt separately.
The worker import tests run in a second blob module worker created by the
page. Its own module code performs the imports because the reviewer observed
Firefox crash when Playwright evaluated a dynamic import inside a worker.
This worker imports a module from the site, attempts to import one from the
second server, and tries the two POSTs and the WebSocket connection. Two more
blob workers test static imports, one from each server. The tests require
the same-site imports to succeed, every cross-origin attempt to fail, and
the second server’s request count to stay at zero.

These timings were measured by the reviewer on 2026-12-10 in Chrome 158 with 2 CPU cores.
The prototype was ready in about 2.5 seconds from a local server. For one million
records and 47 MB of text, a check took 6 seconds and a fix took 19 to 25 seconds
using about 0.5 GB of memory. For 238 MB, the check took 25 seconds and the fix
took 160 seconds using about 1.2 GB. The published page limits fixing to
100,000,000 bytes of unpacked text.
