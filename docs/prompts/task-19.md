```text
TASK 19: release 0.2.0, then move the pins to the new tag

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-19.md, inside one fenced text block. That file goes into the pull request of step 4, not into the release. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

This task creates a tag and a public release. Zenodo then archives the release and gives it a DOI. A published Zenodo record cannot be deleted. Follow the steps in order and stop wherever a step says stop.

WHAT THE REVIEWER FOUND IN TASK 18
Pull request #16 passes the review at commit c49eb80. Its tree equals the reviewer's own rehearsal of the task in every file that the prompt dictates. The saved prompt equals the reviewer's. The five checks passed under Python 3.11 to 3.15 with 577 tests. The site builds were the same under three Python versions and from the wheel, 69 files with the runtime. In Chromium 158, Firefox 155 and WebKit 26.6 all 42 checks and all 19 fixes gave the results of the command line, and the computed colours equal the ten values. The live site equals the reviewer's build of main in all 69 files, and the live demo ran in all three browsers from the reviewer's machine.

STEP 0: close Task 18
1. Read the hosted checks on pull request #16. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Make your local main match origin/main. The tree of origin/main must be 1c23317b909bd29496bd05185d3491e933309a74. Check it with "git rev-parse origin/main^{tree}". If it differs, stop and report. That tree is the one that the reviewer tested.
3. Wait for the checks on main and for the Website workflow on main. All must pass. If a job of the Website workflow fails, run it again once. If a job still fails, stop and report.
4. Fetch https://mrimis.github.io/vcf-gauntlet/ and https://mrimis.github.io/vcf-gauntlet/app/vcf_gauntlet.zip. The front page must return HTTP 200 and show "Version 0.2.0". The zip must have 597,183 bytes and the SHA-256 17b2b5d72691cfd0f21af2016b2b6dcff4b49020947b7832922387e79dba643a. If the page still shows the old version right after the deployment, wait one minute and fetch again, up to five times. If a condition still fails, stop and report.
5. Run the live page in Chromium once more with your script of Task 18, step 0.5, or with a new script that checks the same conditions. Use a fresh browser profile, so that no file of the old deployment comes from a cache. The conditions are the same. In addition the first line of the report of the check must be "vcf-gauntlet check, version 0.2.0". If a condition fails, stop and report.

STEP 1: ask the owner
Ask the owner this question in this chat and wait for the answer: "Is Zenodo still switched on for mrimis/vcf-gauntlet? You see it on zenodo.org under your profile menu, GitHub."
Go on only after a clear yes. If the answer is no or unclear, stop and report.

STEP 2: create the release
1. There must be no tag and no release named v0.2.0. If one exists, stop and report.
2. With the GitHub CLI, create the release v0.2.0 on the commit that origin/main points to. Title: "vcf-gauntlet 0.2.0". Text: docs/releases/0.2.0.md without its first heading line. Not a draft. Not a pre-release.
3. Report the release address, the tag, the commit and the time of publication in UTC.
4. Check that the tree of the tag is 1c23317b909bd29496bd05185d3491e933309a74.
5. Read the text of the release back with the GitHub CLI. Apart from white space at its two ends it must equal docs/releases/0.2.0.md without the first heading line. Report the result.
6. Try the install line of the release text. In a fresh virtual environment outside the checkout, run: python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.2.0"
Then "vcf-gauntlet --version" must print "vcf-gauntlet 0.2.0". A check of a copy of corpus/defects/VG015-positions-zero-based.vcf with a copy of corpus/reference.fa and of its .fai file must end with status 1 and find VG015. Report what you see. If this fails, report it and go on with step 3, because the release cannot be taken back.

STEP 3: wait for Zenodo
1. Zenodo needs a few minutes. Every two minutes, for up to thirty minutes, fetch https://zenodo.org/api/records/25027972/versions/latest and follow its redirect. It gives the newest version of the record. The reviewer fetched it before this task and got version v0.1.0. Wait until it gives version v0.2.0. Change nothing on Zenodo.
2. If version v0.2.0 does not appear in thirty minutes, stop and report. Ask the owner what the GitHub page on Zenodo shows for this release. Do not create a second release.
3. When the record exists, report: the record address, the version DOI, the DOI for all versions, the resource type, the title, the creators with ORCID iD, the licence, the version, the publication date, the description and the list of files with sizes. Fetch https://doi.org/10.5281/zenodo.25027971 as well and report the address where it ends.
4. These must hold. The DOI for all versions is 10.5281/zenodo.25027971. The resource type is dataset. The title equals the title in .zenodo.json. The description equals the description in .zenodo.json, after HTML tags are removed and HTML entities are decoded. There is one creator, "Mishra, Mrinal", with ORCID iD 0000-0001-6581-1726 and no affiliation. The licence is CC BY 4.0. The version is v0.2.0. If one of them fails, stop and report. Do not go on to step 4.

STEP 4: move the pins to the new tag
Create the branch task-19-pins from main. In this step "the version DOI" is the DOI of release 0.2.0 alone and "the date" is the publication date of its Zenodo record. The tag exists now, so rule 25 allows these changes.

WHAT THE REVIEWER TESTED FOR THIS STEP
The reviewer applied points 1 to 3 and 5 to 7 to a copy of the tree, with a made-up date and DOI. ruff and mypy passed. Two tests failed and all others passed. The two are test_readme_purpose_and_links and test_checker_in_guide_and_front_page in tests/test_front_page.py. They take the install line and the sentence before it from the prompt of Task 14, which names main. Point 4 says how they change. With point 4 applied as well, all 577 tests passed on Linux. docs/USAGE.md changed in 7 lines.

1. Set LATEST_RELEASE to "v0.2.0".
2. The install line of the checker names the tag. In src/vcf_gauntlet/usage.py, CHECK_VCF_COMMANDS builds its first line from LATEST_RELEASE, as GET_CORPUS_COMMANDS does. In README.md, section "Check your own VCF", the install line becomes: python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@v0.2.0"
3. The guide no longer says that the checker installs from the main branch.

C1. Usage guide, both editions, first section "Check your own VCF". The paragraph before the commands becomes this line, word for word.
The install line names the latest release. It needs Python 3.11 or newer and Git.

4. The two tests of tests/test_front_page.py. The sentence of C1 comes from section C1 of this prompt, in place of the second line of section C2 of the prompt of Task 14. The install line is compared with the first line of CHECK_VCF_COMMANDS, and a test checks that this line ends with the tag of LATEST_RELEASE. Every other line stays tied to the prompt of Task 14, as it is now. Change no other rule of these tests.
5. The pins. examples/github-actions.yml and the job "Adoption example" in .github/workflows/ci.yml install the tag v0.2.0. Regenerate docs/USAGE.md. After that no file outside docs/prompts, docs/DECISIONS.md, docs/releases, CHANGELOG.md, docs/ROADMAP.md and tests/data names v0.1.0, and outside docs/prompts no install line names main. Report the result of a search that shows it.
6. CITATION.cff: add the line date-released with the date, after the line doi. Change nothing else in it. Do not change .zenodo.json.
7. CHANGELOG.md: the heading of 0.2.0 gets the date, in the form of the heading of 0.1.0. Under the summary line of 0.2.0 add the line "Archived at https://doi.org/<version DOI>.", as 0.1.0 has it. docs/ROADMAP.md: after the item "Publish release 0.1.0 with a DOI." add the ticked item "Publish release 0.2.0 with a DOI."
8. Do not change docs/releases/0.2.0.md. It stays equal to the published release text. Do not edit the published release. Do not change the version, corpus/ or results/.

STEP 5: the About box of the repository
With the GitHub CLI, read the description, the homepage and the topics of mrimis/vcf-gauntlet and report them. Then:
- If the description is empty, set it to: Small VCF test files with known defects, a record of what real tools do with them, and a checker and a fixer for your own VCF. The checker also runs in the browser.
- If the homepage is empty, set it to https://mrimis.github.io/vcf-gauntlet/
- Add each of these topics that is missing: vcf, variant-call-format, bioinformatics, genomics, test-corpus, interoperability, quality-control. Remove no topic.
Change nothing that is already set. Report the three values after the change.

BEFORE YOU FINISH
Run the five local checks. Push. Open a pull request against main. Wait for the hosted checks and report each job. The job "Adoption example" now installs the tag v0.2.0 from GitHub. Do not merge the pull request.

REPORT
Use the report format from AGENTS.md. Add everything that steps 0, 2, 3 and 5 ask you to report, the result of the search of step 4.5, and the file list of the built site with the runtime and with sizes.
```
