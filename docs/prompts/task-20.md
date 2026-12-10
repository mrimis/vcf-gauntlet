```text
TASK 20: after the release: a development version, frozen release texts and the About box

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-20.md, inside one fenced text block. Create no tag and no release. Do not change examples/, tools/ or the workflows. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

WHAT THE REVIEWER FOUND IN TASK 19
Release 0.2.0 is correct. The reviewer checked it without your report. The tag v0.2.0 points at the reviewed tree. The Zenodo record 10.5281/zenodo.25067645 is a dataset under CC BY 4.0 with one creator, the ORCID iD, no affiliation and the description of .zenodo.json. The archive that Zenodo stores holds exactly the 177 files of the tag. The DOI for all versions ends at the new record. An install from the tag into a fresh environment printed version 0.2.0, found VG015 and built a corpus equal to the tagged one.
Pull request #17 passes the review at commit bfe40d7. Its tree equals the reviewer's rehearsal with the real date and DOI in every file that the prompt dictated. The two tests changed as asked. The saved prompt equals the reviewer's. All 577 tests passed under Python 3.11 to 3.15. The build gave the results of the command line in Chromium, Firefox and WebKit.
One point is open. The owner looked at the About box of the repository. Its description is still the old text and it shows no topics. Step 0.5 sets both.

STEP 0: close Task 19
1. Read the hosted checks on pull request #17. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Make your local main match origin/main. The tree of origin/main must be 82d3cd986c847e55b65c35f981863b113f230834. Check it with "git rev-parse origin/main^{tree}". If it differs, stop and report.
3. Wait for the checks on main and for the Website workflow on main. All must pass. If a job of the Website workflow fails, run it again once. If a job still fails, stop and report.
4. Fetch https://mrimis.github.io/vcf-gauntlet/ and https://mrimis.github.io/vcf-gauntlet/use.html. Both must return HTTP 200. The front page must hold the text "vcf-gauntlet@v0.2.0" and must not hold "vcf-gauntlet@main". The guide must hold the sentence "The install line names the latest release." If a page still shows the old text right after the deployment, wait one minute and fetch again, up to five times. If a condition still fails, stop and report.
5. The About box of the repository. With the GitHub CLI:
- Set the description to: Small VCF test files with known defects, a record of what real tools do with them, and a checker and a fixer for your own VCF. The checker also runs in the browser.
- Keep the homepage https://mrimis.github.io/vcf-gauntlet/
- Add these topics: vcf, variant-call-format, bioinformatics, genomics, test-corpus, interoperability, quality-control. Remove no topic.
Then read the description, the homepage and the topics back with the GitHub CLI and put that output into the report. If a command fails, put its error text into the report and go on with the task.
6. Create the branch task-20-dev-version from main.

WHY
The main branch now moves ahead of release 0.2.0. A report, a manifest or a results file from the main branch must not look like release 0.2.0. Citation lines must keep naming the release that Zenodo holds. A release text that is published must not be compared with data that changes later. The next task adds two tools and 42 observations, so these rules come first.

WHAT THE REVIEWER TESTED BEFORE WRITING THIS
The reviewer applied parts A and B to a copy of the tree of step 0.2. Use these facts.
1. ruff, mypy and "vcf-gauntlet verify corpus" passed. On Linux pytest reported 572 passed and 8 skipped. That is two tests removed and three more skipped than before.
2. The commands build, overview, usage and site ran with the version 0.3.0.dev0 without a change to their code.
3. The rebuilt manifest differed in generator_version alone. docs/overview.svg changed in 1 line and docs/USAGE.md in 6 lines, all of them version numbers in the two example reports.
4. README.md and CITATION.cff did not change.

PART A: a development version

A1. Set the package version to 0.3.0.dev0. LATEST_RELEASE stays "v0.2.0".

A2. Add CITED_VERSION to the package, next to LATEST_RELEASE. It is the package version when that is a release version. When the package version is a development version, it is LATEST_RELEASE without its v. A development version is a version that ends in .dev and a number.

A3. Who shows which version.
- Citation lines name CITED_VERSION: the README, both editions of the guide, the About page and CITATION.cff. It is 0.2.0 now, so README.md and CITATION.cff do not change in this task.
- Everything else keeps the package version: the footer of every page, the overview picture, the option --version, the manifest, the harness and the reports of the checker and the fixer with their Cite line and their sentence for a methods section.
- About page, section "How to cite". While the package version is a development version, add this second paragraph, built from the two versions: This site is built from development version 0.3.0.dev0. It holds the work since release 0.2.0.

A4. Rebuild the corpus. Only corpus/manifest.json may change, and only in generator_version. Report the diff.

A5. Republish the results. Rule 20 holds. Push the branch and open the pull request against main, so that the hosted jobs run. The Linux tool job fails once at its comparison, because the harness version changed. That is expected. Download the artifact of that run. In the artifact, observations.jsonl must have the SHA-256 7a5d4d56b9be2d071a874ed600bbf08ce05271f29d53bfc0694e1976d27e358d and repairs.jsonl must have the SHA-256 33ecddca699e370b5444461ce66f04c898a38716e6ef66f899cdb9978858e1d0. These are the committed files. If one differs, stop and report. Copy environment.json and conda-packages.txt from the artifact into results/ unchanged. In environment.json only harness_version may differ from the committed file. If more differs, stop and report. Report the diff of conda-packages.txt.

A6. Regenerate every generated document and picture. Report which files changed.

PART B: release texts are frozen

B1. A release text under docs/releases is frozen once its tag exists. A test may compare the text of the package version with the README, the data or the site only while that version is being prepared. That is the case when the package version is a release version and LATEST_RELEASE is not yet its tag. Otherwise such a test is skipped. Three tests follow this rule:
- test_published_counts_match_catalogue_and_observations, for its release text only. Its README case always runs.
- test_release_notes_preserve_readme_limits_and_provenance.
- test_release_notes_link_to_generated_pages. It now reads the text of the package version in place of the fixed name 0.2.0.md.

B2. Remove the two tests that back sentences of the published text of 0.2.0: test_release_notes_match_fixer_coverage_and_runtime and test_corpus_files_match_release_0_1_0. Remove tests/data/corpus-files-0.1.0.json and its line in .gitattributes. The tag v0.2.0 keeps them. The catalogue and the corpus will grow, and these sentences describe release 0.2.0 alone.

B3. The tests of the citation lines compare with CITED_VERSION: the version in CITATION.cff, the version in the citation paragraph of the README, the same paragraph in the guide and the version in the citation of the About page.

B4. New tests. The package version is a release version or a development version, and nothing else. CITED_VERSION follows the rule of A2 for the present values. The About page holds the paragraph of A3.

PART C: records

C1. AGENTS.md: add standing rule 26: Between releases the package version is a development version that ends in .dev and a number. Citation lines name CITED_VERSION. A release text under docs/releases is frozen once its tag exists, and tests compare it with the README, the data or the site only while its release is being prepared.

C2. docs/DECISIONS.md: a new entry under the title "Tell a development copy from a release", with exactly this text:
After release 0.2.0 the main branch keeps changing. Its package version is now 0.3.0.dev0, so that a report, a manifest or a results file from the main branch cannot be taken for release 0.2.0. The citation lines of the README, the guide, the About page and CITATION.cff name the latest release, because that is what Zenodo holds. A release text is frozen once its tag exists. The tests compare it with the README, the data and the site only while its release is being prepared.

C3. CHANGELOG.md, under "Unreleased": Marked the main branch as development version 0.3.0.dev0. Citation lines name the latest release, and a published release text is no longer compared with later data.

WHAT STAYS
Do not change README.md, CITATION.cff, .zenodo.json, LATEST_RELEASE, an install line or a pin. Do not change docs/releases. Do not change examples/, tools/ or the workflows. Do not change a file under corpus/ other than manifest.json. Do not change observations.jsonl or repairs.jsonl. Do not change the wording of a report of the checker or the fixer.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks on the pull request and report each job. Every job must pass on the final commit. Do not merge the pull request.

REPORT
Use the report format from AGENTS.md. Add:
- the results of step 0: each job of pull request #17, the merge commit and its tree, the jobs of the Website workflow, the results of the two live pages, and the output of the GitHub CLI for the About box after the change
- the diffs of A4 and A5, the SHA-256 of the two artifact files, and the numbers of the hosted runs that you used
- the list of files that A6 changed
- the names of the tests that are skipped now, with the reason that pytest prints
- the file list of the built site with the runtime and with sizes
```
