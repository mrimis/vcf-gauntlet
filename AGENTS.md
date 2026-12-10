# Working on vcf-gauntlet

## Standing rules

1. Python 3.11+. Standard library only at runtime. Dev tools: pytest, ruff, mypy.
2. Determinism. The same seed gives byte-identical files on Linux, macOS and Windows and on every Python version. Do not import the random module. Take every pseudo-random choice from one keyed function built on hashlib.sha256 over seed, label and counter. Each contig and each record class has its own label, so adding content later never changes existing content. Write with newline "\n". Put no date, path or version number inside a corpus file. Corpus files are produced by code and never edited by hand.
3. One defect per file. A defect file may differ from the clean base only by its defect. A test must prove it.
4. The clean base is the answer key. When a defect can be repaired (naming, order, representation), a correct repair gives back the clean base, record for record. Design the base for that.
5. Every defect has a stable ID (VG001, VG002 ...), one catalogue file and one injector function. IDs are never reused or renumbered.
6. No real human data. Synthetic mini-genome only. Human-like contig names are fine.
7. No claims from memory. Do not state how any tool behaves, or what the VCF spec says, unless a test in this repo shows it or a URL is cited next to the claim. Leave unknown fields empty.
8. Results are observations, not verdicts. Record tool, version, exact command, exit code, stderr tail and output hash. Never call a tool buggy.
9. Keep files tiny. Reference under 20 kb in total. Each VCF under 200 records.
10. Canonical corpus files are plain text. Compression and indexing happen later inside the harness.
11. The build checks its own invariants and stops with a clear error if one is broken.
12. Do only the task given. If you think the plan is wrong, say so instead of changing it.
13. Use `Mrinal Mishra <3602191+mrimis@users.noreply.github.com>` as both author and committer for every commit in this repository. Before each commit, including an amend, check `git config user.email` and `git config user.name`. If either differs, set the corresponding value with `git config --local user.email '3602191+mrimis@users.noreply.github.com'` or `git config --local user.name 'Mrinal Mishra'`. Never commit with an institutional email.
14. Start every task from an up-to-date `main`. Fetch the remote and check that local `main` matches `origin/main` before creating the task branch.
15. After each push, wait for the hosted checks with the GitHub CLI and report each job.
16. Defect tests must establish their expected differences independently of the injector. Never reuse injector code in the comparison helper.
17. A hosted macOS job that got no runner after one re-run may be waived when three things hold: it recorded zero steps, every other hosted job passed, and the five local checks passed on macOS on the same commit. Record each waiver in the pull request description. A job that ran and failed is never waived.
18. A task branch may hold several commits. Never force-push. Pull requests are squash-merged.
19. Text from the results, the corpus or the catalogue is shown as recorded. Escape it for the output format and change nothing else.
20. Files under results/ come only from the hosted workflow's artifact. Never edit them by hand.
21. Never create a tag or a release unless the task says so in plain words.
22. Recorded commands are shown as lines that a POSIX shell reads back as the recorded arguments. A test checks every shown command.
23. The page check.html sends no data. Every request is a GET without a body and without a query string, to its own site, for one of its own program files or demo files. It makes no request while a run is working. The worker that reads the file runs under the content policy of the page. A browser test checks it.
24. Runtime files of other projects are never committed. They are fetched from the pinned address and checked against the pinned SHA-256 values.
25. An install line, a clone line or a pin that the repository publishes names a tag only after that tag exists. LATEST_RELEASE changes in the task that follows the release. The text of a release under docs/releases may name its own tag.
26. Between releases the package version is a development version that ends in .dev and a number. Citation lines name CITED_VERSION. A release text under docs/releases is frozen once its tag exists, and tests compare it with the README, the data or the site only while its release is being prepared.

VG008 uses CRLF on every line. VG020 omits the final LF. These are the two exceptions to rule 2's LF requirement.

## Before finishing any task

From the repository root, install the development extra with `python -m pip install -e ".[dev]"` and run all five checks.

```sh
ruff check
ruff format --check
mypy
pytest
vcf-gauntlet verify corpus
```

Fix failures and rerun the checks. Report a check as passed only after running it. If a tool could not be installed or run, say so in the report.

## Report format

1. Summary in 5 lines or fewer.
2. File tree.
3. Verification: each command you ran and the real tail of its output.
4. Deviations from the task, and why.
5. Questions or risks for the reviewer.
6. Git: branch name and commit hash.
