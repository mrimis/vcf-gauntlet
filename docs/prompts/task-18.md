```text
TASK 18: stronger colours for the result groups and preparation of release 0.2.0

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-18.md, inside one fenced text block. Create no tag and no release. Do not change examples/. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

WHAT THE REVIEWER FOUND IN TASK 17
Pull request #15 passes the review at commit 835b246. The reviewer ran the built site in Chromium 158, Firefox 155 and WebKit 26.6. In each browser all 42 checks and all 19 fixes gave the exit status, the report, the JSON and the downloaded bytes of the command line. In each browser the worker of the page could not reach a second server, and the server of the site received no request while a file was processed. The five checks passed under Python 3.11 to 3.15. The four saved prompts equal the prompts of the reviewer.

STEP 0: close Task 17 and test the live page
1. Read the hosted checks on pull request #15. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Make your local main match origin/main. The tree of origin/main must be b6df9a618f6b615884b51e3106f76b42221acdf7. Check it with "git rev-parse origin/main^{tree}". If it differs, stop and report. That tree is the one that the reviewer tested.
3. Wait for the checks on main and for the Website workflow on main. This is the first deployment that fetches the runtime. If its build job or its deploy job fails, run the failed job again once. If it fails again, stop and report its error text. Change no repository setting.
4. Fetch these ten live addresses, all under https://mrimis.github.io/vcf-gauntlet/ : check.html, app/check.js, app/worker.js, app/vcf_gauntlet.zip, app/demo.vcf, app/pyodide/pyodide.mjs, app/pyodide/pyodide.asm.mjs, app/pyodide/pyodide.asm.wasm, app/pyodide/python_stdlib.zip and app/pyodide/pyodide-lock.json. Report the HTTP status, the Content-Type and the number of bytes of each. Each must return 200. check.html must hold the text "worker-src 'self' blob:". pyodide.asm.wasm must have 9,597,892 bytes and the SHA-256 e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329. If check.html returns 404 right after the deployment, wait one minute and fetch again, up to five times. If one of these conditions fails, stop and report.
5. Run the live page in a real browser. Write a short Playwright script for this and do not commit it. Use Chromium. Use Firefox and WebKit as well if their Playwright builds are already on this machine. In each browser:
- Open https://mrimis.github.io/vcf-gauntlet/check.html and wait until the element with the id main has data-state "ready".
- Click the button with the id demo-button. Wait until the text of the element with the id report holds the line "RESULT: 5 of 20 known defects found." and data-state is "done". The report must then have data-exit "1" and must name VG004, VG008, VG013, VG015 and VG019.
- Click the button with the id fix-button. Wait until the report holds the line "AFTER: 1 of 20 known defects found in the output." and data-state is "done". data-exit must be "1". The report must also hold the line "BEFORE: 5 of 20 known defects found.".
- Download the file behind the link with the id download-fixed. It must equal corpus/defects/VG015-positions-zero-based.vcf byte for byte.
- Record every request of the session. Every request must be a GET without a body and without a query string for an address under https://mrimis.github.io/vcf-gauntlet/. Do not count blob addresses of the page itself. A request that the browser itself makes for a favicon is not a request of the page: report it and do not count it.
Report for each browser: its version, the two values of data-exit, whether the download equals the corpus file, the number of requests, and the seconds from opening the page to "ready". If a condition fails in a browser, stop and report.
6. Report the description, the homepage and the topics of the repository as the GitHub CLI shows them. Change none of them.
7. Create the branch task-18-release-prep from main.

WHAT THE REVIEWER TESTED BEFORE WRITING THIS
The reviewer applied parts A and B to a copy of the tree of step 0.2 and ran the present tests. Use these facts.
1. On Linux all 573 tests that ran passed after the changes, with the old and with the new environment.json. ruff, mypy and "vcf-gauntlet verify corpus" passed too.
2. Without the change of B5 in usage.py one test fails. It looks for the citation paragraph of the README in the guide.
3. The rebuilt manifest differed in generator_version alone.
4. docs/overview.svg changed in 321 lines: the fills of 315 cells and of 5 legend marks, and the version text.
5. docs/USAGE.md changed in 7 lines: the version in the two example reports and the citation paragraph.
6. The lowest contrast ratio between the letter ink and a new fill was 7.19 in light mode and 7.19 in dark mode.

PART A: stronger colours for the five result groups

WHY
In the overview picture each cell tells its group by a letter and by a fill. The present fills are pale and close to each other. The reviewer measured the distance between every two of the five fills in the OKLab colour space, times 100, for normal vision and for simulated protanopia and deuteranopia. The smallest distance was 3.8, 2.3 and 2.7 in light mode and 4.2, 2.2 and 2.4 in dark mode. With the fills below it is 9.1, 9.1 and 8.8 in light mode and 10.0, 7.0 and 7.3 in dark mode. The letters keep a contrast ratio of at least 7. Only ten values change. The layout, the letters and the seven other badge colours stay as they are.

A1. In src/vcf_gauntlet/site.css set these ten values. Change no other colour.
Light mode:
--same #e5f7dc
--nonzero #edab9f
--none #d2d8e2
--base #96bdfd
--differs #ffd097
Dark mode:
--same #0e5c58
--nonzero #942b3e
--none #2d323d
--base #00437c
--differs #4a3b05

A2. In src/vcf_gauntlet/overview.py the standalone picture gets the five light values of A1 for same, nonzero, none, base and differs. Change no other value there.

A3. Regenerate docs/overview.svg. Apart from these fills and the version text of part B, nothing in it may change. Report the number of changed lines.

A4. Add a test. It reads the colours from site.css and from overview.py, not from a copy inside the test.
- The five light values of site.css equal the five values of overview.py.
- In light mode and in dark mode, the contrast ratio between the letter ink (--tag-ink) and each of the five fills is at least 7. Use the definitions of WCAG 2.2: https://www.w3.org/TR/WCAG22/#dfn-relative-luminance and https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio
If your test finds a ratio below 7, stop and report.

A5. The reviewer checks the look of the picture and of the tables in three browsers, in light mode and in dark mode. You need not judge the look.

A6. Record the decision in docs/DECISIONS.md as a new entry in the form that the file uses, under the title "Give the five result groups stronger fills", with exactly this text:
A reader should tell the five result groups of the overview picture apart at a glance, also with red-green colour blindness and in dark mode. The reviewer chose ten fills, five for light mode and five for dark mode. A test checks that each fill has a contrast ratio of at least 7 with the letter ink, by the definition of WCAG 2.2 (https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio). The reviewer measured how far apart the fills are as distances in the OKLab colour space (https://bottosson.github.io/posts/oklab/), times 100, for normal vision and for simulated protanopia and deuteranopia with the matrices of Machado, Oliveira and Fernandes (https://doi.org/10.1109/TVCG.2009.113). In light mode the smallest distance between two groups rose from 3.8 to 9.1 for normal vision, from 2.3 to 9.1 for protanopia and from 2.7 to 8.8 for deuteranopia. In dark mode it rose from 4.2 to 10.0, from 2.2 to 7.0 and from 2.4 to 7.3. The lowest contrast ratio of the letters went from 9.4 to 7.2 in light mode and from 7.3 to 7.2 in dark mode. No test in this repository repeats the distance measurements. The letter in each cell still names its group without colour.

PART B: prepare release 0.2.0

B1. Set the version to 0.2.0 in the package and in CITATION.cff. Do not change LATEST_RELEASE. Do not change an install line, a clone line or a pin anywhere. Until the tag v0.2.0 exists they name main or v0.1.0, so that every published command works at every commit. The next task changes them after the release. In this task no install line, clone line or pin names v0.2.0. The tag is named only in docs/releases/0.2.0.md, in docs/DECISIONS.md and in the saved prompt.

B2. Rebuild the corpus. Only corpus/manifest.json may change, and only in generator_version. Report the diff.

B3. Republish the results. Rule 20 holds. Push the branch and open the pull request against main now, so that the hosted jobs run. The Linux tool job fails once at its comparison, because the harness version in environment.json changed. That is expected. Download the artifact of that run. In the artifact, observations.jsonl must have the SHA-256 7a5d4d56b9be2d071a874ed600bbf08ce05271f29d53bfc0694e1976d27e358d and repairs.jsonl must have the SHA-256 33ecddca699e370b5444461ce66f04c898a38716e6ef66f899cdb9978858e1d0. These are the committed files. If one differs, stop and report. Copy environment.json and conda-packages.txt from the artifact into results/ unchanged. In environment.json only harness_version may differ from the committed file. If more differs, stop and report. Report the diff of conda-packages.txt. Then regenerate the generated documents, commit and push. Every job must pass on the final commit.

B4. CITATION.cff and .zenodo.json.
- CITATION.cff: remove the line date-released. The date of release 0.2.0 comes in the next task.
- CITATION.cff: the message becomes: Please cite this dataset when you use the vcf-gauntlet corpus, its checker or its fixer.
- The abstract in CITATION.cff and the description in .zenodo.json both become exactly this text, on one line: vcf-gauntlet is a corpus of small synthetic VCF files. Each file changes one condition of a clean base file, and a catalogue defines every change. A results table records how real tools react to each file, with one operation, one file and one tool version per observation. A checker looks for the same defects in a user's own VCF file. A fixer repairs the ones that it can repair without changing a position, an allele or a genotype. Both also run in a web browser, on the user's own computer. The results can be browsed at https://mrimis.github.io/vcf-gauntlet/. The corpus, the catalogue and the results are licensed under CC BY 4.0 and the code is licensed under MIT.
- Change nothing else in either file. The title, the type dataset, the DOI, the creator, the keywords and the licence stay.

B5. One DOI in every citation line. The reports of the checker and the fixer and the About page already give the DOI that stands for all releases. The README and the guide now do the same.
- README.md, section "How to cite". The text before the two links becomes: Mrinal Mishra. *vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour*. Dataset, version 0.2.0. Zenodo. https://doi.org/10.5281/zenodo.25027971. This DOI stands for all releases and always resolves to the latest one. Each release also has a DOI of its own, listed on that page.
- Keep the two links that follow the citation. Change nothing else in the README.
- The guide, in both editions, shows the same paragraph. In src/vcf_gauntlet/usage.py the version in it is the package version and the DOI comes from CONCEPT_DOI. Remove the address of the DOI of release 0.1.0 from usage.py. In the HTML edition the DOI is a link, as before. Change nothing else in the guide. Its pins stay as B1 says.
- The present test that finds the citation paragraph of the README in the guide still holds.
- Record the decision in docs/DECISIONS.md as a new entry under the title "Give one DOI in every citation line", with exactly this text:
The README, the guide, the About page and the reports of the checker and the fixer give the same DOI, the one that stands for all releases, together with the version that is cited. A reader then finds one DOI wherever the project asks for a citation, and the citation line needs no change after a release is archived. Each release keeps a DOI of its own on Zenodo, and the changelog records it.

B6. pyproject.toml: the description becomes "A public corpus of small VCF files with known defects, a table of how real tools react to each one, and a checker and a fixer for your own VCF files". Keep the classifiers and the keywords.

B7. CHANGELOG.md: add the heading "0.2.0" above the heading of 0.1.0, with this line under it: The checker, the fixer, the recorded repairs and the page that runs the checker and the fixer in the browser.
Move every entry that now sits under "Unreleased" below that line. Add these two entries at the top of them:
- Gave the five result groups stronger fills in the overview picture and in the result tables, with a tested contrast ratio of at least 7 for the letters.
- The README and the guide now cite the DOI that stands for all releases, as the reports of the checker and the fixer do.
Keep an empty "Unreleased" heading at the top. Add no date. The date comes in the next task.

B8. docs/ROADMAP.md: after the line "Version 0.1.0 is the first public release." add the line: Version 0.2.0 adds the checker, the fixer, the recorded repairs and the page that runs the checker and the fixer in the browser.

B9. Add docs/releases/0.2.0.md. It becomes the text of the GitHub release. Write it with exactly the content between the two marker lines below. Two kinds of text stand for something else. A name between two tildes stands for inline code: write it with the Markdown mark for inline code in place of the tildes. A line in round brackets is an instruction to you. The lines after such an instruction, up to the next empty line, are the content that it speaks of.

---- start of docs/releases/0.2.0.md ----
# vcf-gauntlet 0.2.0

vcf-gauntlet is a public corpus of small Variant Call Format (VCF) files with known defects and a table of how real tools react to each one. This release adds a checker and a fixer for your own VCF files, and a page that runs both in your browser.

The corpus contains 20 defects, with 9 tools, 15 operations and 315 observations in the results. [Browse the corpus and results](https://mrimis.github.io/vcf-gauntlet/)

## What is new

- The command ~vcf-gauntlet check~ looks for the defects of the catalogue in your own VCF. For each finding it shows what it saw in your file and what the recorded tools did with the test file that has the same defect.
- The command ~vcf-gauntlet fix~ writes a repaired copy and leaves your own file as it is. It repairs 11 of the 20 defects, the ones that it can repair without changing a position, an allele or a genotype. Then it reads its output back and compares it with the input, record by record.
- For 8 of the 9 defects that the fixer leaves, the list of repairs holds a command of another tool that was run on the test file and gave back the clean file. [Repairs with other tools](https://mrimis.github.io/vcf-gauntlet/repairs.html)
- The page [Check your VCF](https://mrimis.github.io/vcf-gauntlet/check.html) runs the same checker and fixer in your browser, with nothing to install. The file stays on your computer.
- Every report ends with a line to cite and a sentence for a methods section.
- The [message index](https://mrimis.github.io/vcf-gauntlet/messages.html) links the retained messages of the recorded tools to the observations that printed them.
- The [usage guide](https://mrimis.github.io/vcf-gauntlet/use.html) has examples for pytest, for a shell and for GitHub Actions that test your own tool against the corpus.

## Install and run

(Show these four lines in one fenced block of the type sh.)
python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.2.0"
vcf-gauntlet check my.vcf.gz
vcf-gauntlet check my.vcf.gz --reference genome.fa
vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz

The install needs Python 3.11 or newer and Git. The commands read the file on your computer and send nothing anywhere. Some checks need the reference genome that the file was made with.

## Get and verify the corpus

(Show these four lines in one fenced block of the type sh.)
git clone --branch v0.2.0 --depth 1 https://github.com/mrimis/vcf-gauntlet.git
cd vcf-gauntlet
python -m pip install -e .
vcf-gauntlet verify corpus

The corpus files are byte for byte those of release 0.1.0. Only the generator version in the manifest differs.

## Limits

(Put here the paragraph that the README has under "Limits", word for word.)

The checker looks for the defects of the catalogue and for nothing else. A file without a finding can still have other problems.

## How it was built

(Put here the paragraph that the README has under "How it was built", word for word.)

## How to cite

Mrinal Mishra. *vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour*. Dataset, version 0.2.0. Zenodo. https://doi.org/10.5281/zenodo.25027971

That DOI stands for all releases and always resolves to the latest one. Each release also has a DOI of its own, listed on that page.

## Licences

(Put here the paragraph that docs/releases/0.1.0.md has under "Licences", with v0.2.0 in place of v0.1.0 in its two addresses.)

The page in the browser runs on Pyodide 314.0.8, which is licensed under MPL-2.0. The site fetches the files of Pyodide when it is built. They are not part of this release.
---- end of docs/releases/0.2.0.md ----

B10. Tests for the release text.
- The tests of tests/test_project_metadata.py that read docs/releases/<version>.md pass for 0.2.0 without a change to their rules.
- A new test checks the numbers of the text against the repository: 11 against the number of defects that the fixer repairs, 20 against the catalogue, the sentence that starts with "For 8 of the 9 defects" against the text that the function coverage of repair_pages.py returns, and 314.0.8 against the pin of the runtime.
- Add the file tests/data/corpus-files-0.1.0.json with the value of "files" in the manifest of the tag v0.1.0, taken with "git show v0.1.0:corpus/manifest.json", as JSON with LF line endings. A new test checks that "files" in corpus/manifest.json equals it. This test backs the sentence about the corpus files. A later task that changes a corpus file on purpose changes this test.
- A new test checks that every address of the site in the text names a page that the site build writes.

B11. AGENTS.md: add standing rule 25: An install line, a clone line or a pin that the repository publishes names a tag only after that tag exists. LATEST_RELEASE changes in the task that follows the release. The text of a release under docs/releases may name its own tag.
Record the decision in docs/DECISIONS.md as a new entry under the title "Name a tag only after it exists", with exactly this text:
Until the tag v0.2.0 is published, every install line, clone line and pin in the repository names main or v0.1.0, so that each published command works at every commit. The release text under docs/releases names its own tag, because it is published together with that tag. After the release, a follow-up change moves LATEST_RELEASE and the pinned lines to the new tag and records the date and the DOI of the release in the changelog.

B12. Regenerate every generated document and picture. Report which files changed.

WHAT STAYS
Do not change LATEST_RELEASE, an install line, a clone line or a pin. Do not change examples/, tools/ or the workflows. Do not change a file under corpus/ other than manifest.json. Do not change observations.jsonl or repairs.jsonl. Do not change docs/releases/0.1.0.md. Do not create a tag or a release.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks on the pull request and report each job. Every job must pass on the final commit. Do not merge the pull request.

REPORT
Use the report format from AGENTS.md. Add:
- the results of step 0: each job of pull request #15, the merge commit and its tree, the jobs of the Website workflow, the table of the ten live addresses, the results of each browser on the live page, and the description, the homepage and the topics of the repository
- the diffs of B2 and B3, the SHA-256 of the two artifact files, and the numbers of the hosted runs that you used
- the lowest contrast ratio that your test computed in each mode
- the number of changed lines of docs/overview.svg and the list of files that B12 changed
- the file list of the built site with the runtime and with sizes, and the SHA-256 of app/vcf_gauntlet.zip
```
