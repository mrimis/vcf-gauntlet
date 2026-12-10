```text
TASK 8: release 0.1.0 and record its DOI

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-08.md, inside one fenced text block. That file goes into the pull request of step 4, not into the release.

This task creates a tag and a public release. Zenodo then archives the release and gives it a DOI. A published Zenodo record cannot be deleted. Follow the steps in order and stop wherever a step says stop.

STEP 0: close Task 7
1. Read the hosted checks on pull request #7. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Make your local main match origin/main. The tree of origin/main must be 5342d73eca5374a317745da5a9b565152af8d949. Check it with "git rev-parse origin/main^{tree}". If it differs, stop and report. That tree is the one the reviewer checked.
3. Wait for the checks on main and for the Website workflow on main. All must pass. Then fetch https://mrimis.github.io/vcf-gauntlet/ and https://mrimis.github.io/vcf-gauntlet/base.html. Both must return HTTP 200 and the front page must show "Version 0.1.0". If not, stop and report.

STEP 1: ask the owner
Ask the owner these two questions in this chat and wait for the answers.
  a. "Is Zenodo switched on for mrimis/vcf-gauntlet? You see it on zenodo.org under your profile menu, GitHub."
  b. "Is 0000-0001-6581-1726 your ORCID iD?"
Go on only after a clear yes to both. If either answer is no or unclear, stop and report.

STEP 2: create the release
1. There must be no tag and no release named v0.1.0. If one exists, stop and report.
2. With the GitHub CLI, create the release v0.1.0 on the commit that origin/main points to. Title: "vcf-gauntlet 0.1.0". Text: docs/releases/0.1.0.md without its first heading line. Not a draft. Not a pre-release.
3. Report the release address, the tag, the commit and the time of publication in UTC.
4. Check that the tag's tree is 5342d73eca5374a317745da5a9b565152af8d949.

STEP 3: wait for Zenodo
1. Zenodo needs a few minutes. Look for the record every two minutes for up to thirty minutes, through Zenodo's public API or through https://zenodo.org/badge/latestdoi/<GitHub repository id>. Change nothing on Zenodo.
2. If no record appears in thirty minutes, stop and report. Ask the owner what the GitHub page on Zenodo shows for this release. Do not create a second release.
3. When the record exists, read it through the public API and report: the record address, the version DOI, the DOI for all versions, the resource type, the title, the creators with ORCID iD, the licence, the version, the publication date and the list of files with sizes.
4. These must hold: the resource type is dataset. The title equals the title in .zenodo.json. There is one creator, "Mishra, Mrinal", with ORCID iD 0000-0001-6581-1726 and no affiliation. The licence is CC BY 4.0. If one of them fails, stop and report. Do not go on to step 4.

STEP 4: record the DOI in the repository
Create the branch task-08-doi from main. In this step "the concept DOI" is the DOI for all versions and "the version DOI" is the DOI of release 0.1.0.
1. Store the concept DOI once in the package. A test checks that CITATION.cff, README.md and the About page all carry it.
2. CITATION.cff: add "doi" with the concept DOI and "date-released" with the publication date of the Zenodo record. Change nothing else in it.
3. Do not change .zenodo.json. It keeps exactly its six keys.
4. README.md: add a DOI badge for the concept DOI under the title, with Zenodo's badge image. Rewrite "How to cite" as: Mrinal Mishra. *vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour*. Dataset, version 0.1.0. Zenodo. https://doi.org/<version DOI>. Then one more sentence: Each release has its own DOI, and https://doi.org/<concept DOI> always resolves to the latest release. Keep the two links that follow the citation.
5. About page: the citation shows the version and https://doi.org/<concept DOI> as a link.
6. Do not change docs/releases/0.1.0.md. It stays equal to the published release text. Do not edit the published release. Change the test that compares the release notes with the README so that it covers the Limits and the "How it was built" paragraphs only.
7. CHANGELOG.md: the heading becomes "0.1.0 · <publication date>". Add the line "Archived at https://doi.org/<version DOI>." under "First public release."
8. docs/ROADMAP.md: move the line "Version 0.1.0 is the first public release." below the title. Under "Coverage and access" add a ticked item: "Publish release 0.1.0 with a DOI."
9. src/vcf_gauntlet/site.css: write the phone media query as "(max-width: 43rem)", the form the stylesheet already uses elsewhere. Repeat the 390 px measurements of Task 7, part B7. They must still hold.
10. Do not change the version. Do not change corpus/ or results/.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add everything that steps 2 and 3 ask you to report.
```
