```text
TASK 10: make the corpus easy to adopt

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-10.md, inside one fenced text block. Create the branch task-10-adopt from an up-to-date main. Create no tag and no release. Do not change the version, corpus/ or results/.

BACKGROUND
Release v0.1.0 can already be used without a clone. The reviewer ran these three commands on Linux with Python 3.12 and got 26 files that equal corpus/ byte for byte:
  python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.1.0"
  vcf-gauntlet build --out corpus
  vcf-gauntlet verify corpus
This task shows people how to use the corpus in their own tests. Everything the new page tells a reader to do must work with release v0.1.0 as it is published.

PART A: examples that run
A1. Store the latest released tag once in the package: LATEST_RELEASE = "v0.1.0". Every example and page takes the tag from there or is tested against it.
A2. examples/toy_tool.py. A small reader that stands in for "your tool". Standard library only. It takes one VCF path, exits 0 when it accepts the file and 1 with one line on stderr when it rejects it. It applies exactly these five rules to the bytes of the file, in this order:
  1. A carriage return anywhere rejects the file.
  2. A file that does not end with a line feed is rejected.
  3. A record whose CHROM has no ##contig line is rejected.
  4. A contig whose records form more than one block is rejected.
  5. A record whose POS is lower than the POS of the record before it on the same contig is rejected.
  The reviewer's own implementation of these rules accepts base.vcf, rejects VG002, VG004, VG008, VG009, VG012 and VG020, and accepts the other fourteen defect files. If yours differs, stop and report.
A3. examples/test_with_vcf_gauntlet.py. A pytest module that a reader can copy. It reads the corpus folder from the environment variable VCF_GAUNTLET_CORPUS, with "corpus" as the default. It reads manifest.json to find the files. It holds one table with a decision, "accept" or "reject", for every defect ID, and a COMMAND list that points at toy_tool.py. It has one test for the clean base and one parametrised test with one case per defect, named by its ID. A defect without a decision fails with a message that names the ID. Comments at the top tell the reader the two things to change: COMMAND and the table. Keep it under 60 lines.
A4. examples/run_all.sh. A POSIX shell script: "sh run_all.sh CORPUS_DIR COMMAND [ARG ...]". It runs the command on base.vcf and on every defect file and prints the exit status, a tab and the path, one line per file.
A5. examples/github-actions.yml. A workflow a reader can copy into their own repository. Its steps: check out the reader's repository, set up Python, install vcf-gauntlet at LATEST_RELEASE with pip from GitHub together with pytest, build the corpus into the folder vcf-gauntlet-corpus, verify it, and run the reader's test with VCF_GAUNTLET_CORPUS set to that folder. Use the action versions that .github/workflows/ci.yml uses.
A6. Tests in tests/.
  - The example module passes when it is run with pytest in a subprocess against corpus/.
  - The decisions of toy_tool.py equal the list in A2 for all 21 VCF files.
  - Removing one decision from a copy of the example makes it fail, and the output names the missing ID.
  - run_all.sh with the toy tool prints 21 lines whose statuses agree with A2. Skip this test on Windows.
  - Every tag in examples/ and on the new page equals LATEST_RELEASE.
A7. Add a hosted job named "Adoption example" to the checks. It runs on ubuntu-latest. It does not install the checkout. It runs the same commands as examples/github-actions.yml: it installs the release with pip from GitHub, builds the corpus into vcf-gauntlet-corpus, verifies it and runs examples/test_with_vcf_gauntlet.py against that folder. A test checks that every "run:" line of examples/github-actions.yml appears in that job, apart from the path of the test file.

PART B: data files on the site
B1. The site gains a folder data/ with three files: catalogue.json, observations.jsonl and environment.json. The last two are byte copies of the files in the results directory. catalogue.json holds every catalogue entry with all its fields and the path of its file in the corpus. It is written with two-space indentation, a final line feed and keys in a fixed order.
B2. Tests: the two copies are byte-identical to their sources. catalogue.json agrees with the TOML files and with manifest.json. Two builds are identical.

PART C: the page "Use the corpus"
C1. One source, two outputs. A new command "vcf-gauntlet usage --out FILE" writes docs/USAGE.md. The site gets use.html with the same sections. Both show the example files word for word, read from examples/. A test fails when docs/USAGE.md is stale. A test checks that each example file appears unchanged in both outputs.
C2. Sections, in this order.
  1. Get the corpus. Three ways. With pip and the build command, as in the background above. Say that this route needs git on the machine. With git clone at the tag. As single files from the site, or as the release archive on Zenodo, reached through the concept DOI.
  2. Check what you got. The verify command, and the sha256 values in manifest.json for people who do not use Python.
  3. Test your tool with pytest. The example module and the toy tool.
  4. Test your tool from a shell. run_all.sh.
  5. Run it in GitHub Actions. The example workflow.
  6. Read the published observations. The three files under data/ with their addresses on the site, and a table of every field in manifest.json, in a catalogue entry and in an observation, with one line of meaning each. Take each meaning from docs/METHOD.md or from the code. A test checks that the documented field names equal the field names in the files.
  7. Pin a release and cite it. Pin the tag. The content of a file can change between releases, and an ID keeps its meaning for good. Then the citation as in the README.
C3. Wording. Plain sentences. No statement about how any real tool behaves. The toy tool is called a stand-in every time it is mentioned.
C4. Navigation. The menu on every page becomes Overview, Results, Use, Operations, About. The front page gets a third entry link, "Use it in your tests". The menu must not cause sideways scrolling at 320 px.
C5. README.md: a new section "Use it in your own tests" directly after the counts line. Three sentences and a link to docs/USAGE.md and to the page on the site.
C6. All site tests from Tasks 6 and 7 still hold for the new page and the new files.

PART D: records
D1. CHANGELOG.md under "Unreleased". docs/ROADMAP.md: add and tick an item for this page under "Coverage and access".
D2. docs/DECISIONS.md: record that examples pin the latest released tag and not the development version, and why.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the file list of the built site with sizes, the decisions of the toy tool for all 21 files and the output of the "Adoption example" job.
```
