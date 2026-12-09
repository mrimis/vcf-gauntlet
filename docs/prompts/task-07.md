```text
TASK 7: site fixes from review and preparation of release 0.1.0

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-07.md, inside one fenced text block. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

STEP 0: close Task 6
1. Read the hosted checks on pull request #6. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the Website workflow on main. Report the outcome of its build job and of its deploy job. Then fetch https://mrimis.github.io/vcf-gauntlet/ and report the HTTP status and whether the page holds the four counts. If the deploy job failed, report its error text, change no repository setting and go on with the task.
3. Make your local main match origin/main. Create the branch task-07-release-prep from it.

PART A: the site shows recorded text exactly as recorded
A1. Rule A4 of Task 6 said to write no date and no absolute path into any page. That rule was meant only for text that the generator writes itself. Remove the code that replaces dates and paths with placeholders.
A2. Every piece of text that comes from the results, the corpus or the catalogue is escaped for HTML and changed in no other way. Each tool version line appears exactly as recorded.
A3. Remove the sentence about placeholders from the About page.
A4. Tests. For every observation, each stderr tail line, each report head line and the tool version line appear on the site character for character. A fake observation whose stderr holds a date, a POSIX path and a Windows path shows all three unchanged. Keep the "<script>" test.

PART B: site improvements
B1. Changed lines. Each listed line starts with its line number in its own file, counted from 1. A side without lines says "No lines". The line-ending marks of VG008 and VG020 stay. Test: on every defect page, each listed number and text equal that line of the clean base (Before) or of the defect file (After).
B2. Commands. Show a step as its arguments joined by single spaces. Put an argument in double quotes only when it holds white space. Add no other quoting. Tests: bcftools-norm shows exactly "bcftools norm -f {reference} {input}". The first htslib step shows exactly "bgzip -c {input} > {workdir}/input.vcf.gz".
B3. Clean base page. Add base.html. It gives the numbers of records, samples and contigs, read from base.vcf. It lists the header lines of base.vcf. It links to base.vcf and to each support file. It shows every observation for base.vcf in the same form as a defect page. In the per-tool tables the clean base row links to base.html. Each defect page links to base.html next to its downloads.
B4. Anchors. Every observation block has an id equal to its operation ID. Every result cell in the per-tool tables links to its observation block on the defect page or on base.html. Every operation heading on operations.html has an id equal to the operation ID, and each operation column header links to it. A cell link keeps the look of its badge and shows an outline on keyboard focus.
B5. Footer and entry links. Every page ends with a footer: the package version, "Code: MIT", "Data: CC BY 4.0", a link to the repository and a link to the citation section of about.html. On index.html, two links sit below the pitch: "Source on GitHub" and "How to cite".
B6. Head metadata. Every page has a meta description and the Open Graph tags og:title, og:description and og:type. The index uses the pitch. A defect page uses the defect summary. Add no image and no script.
B7. Phones. On screens narrower than 43rem: the first column of every table stays in view while the table scrolls sideways. The per-tool tables hide the title column, and each ID link there has the defect title in its title attribute and an aria-label of the form "VG001: <title>". The summary table hides the category and spec validity columns. Check this in a browser at a width of 390 px: each tool with one operation shows its whole table without sideways scrolling, every other per-tool table shows the ID column and at least two result columns in full, and the summary table shows the ID, the title and at least one count column in full. Wide screens keep the present layout.
B8. About page. Add a section "How it was built" with exactly the paragraph that the README has under that heading. A test checks that the two paragraphs are equal.
B9. All tests from Task 6, part A6 still hold for the new pages and links.

PART C: metadata for Zenodo
C1. Background. Zenodo's release importer reads only title, authors, abstract, keywords, license and message from CITATION.cff. It cannot take the record type from that file. A .zenodo.json file can set the type, and when it exists Zenodo ignores CITATION.cff. So both files must carry the same facts. Sources, read on 2026-12-09: site/zenodo_rdm/vcs/schemas.py and site/zenodo_rdm/vcs/release.py in https://github.com/zenodo/zenodo-rdm, and invenio_rdm_records/services/vcs/metadata.py in https://github.com/inveniosoftware/invenio-rdm-records.
C2. Add .zenodo.json at the repository root, UTF-8 with LF line endings, with exactly these keys: "title", "description", "upload_type", "creators", "keywords", "license". upload_type is "dataset". creators is one entry with "name": "Mishra, Mrinal" and "orcid": "0000-0001-6581-1726". license is "CC-BY-4.0". title and keywords equal those in CITATION.cff. description equals the abstract in CITATION.cff. No affiliation.
C3. In CITATION.cff, write the abstract as one double-quoted scalar on one line, so that a test can read it without a YAML library. Use exactly this abstract: vcf-gauntlet is a corpus of small synthetic VCF files. Each file changes one condition of a clean base file, and a catalogue defines every change. A results table records how real tools react to each file, with one operation, one file and one tool version per observation. The results can be browsed at https://mrimis.github.io/vcf-gauntlet/. The corpus, the catalogue and the results are licensed under CC BY 4.0 and the code is licensed under MIT.
C4. Test: .zenodo.json is valid JSON with exactly the six keys, and its title, description, keywords, license, author name and ORCID iD agree with CITATION.cff.

PART D: prepare release 0.1.0
D1. Set the version to 0.1.0 in the package, in CITATION.cff and in the citation line of the README. Add no release date anywhere. The date comes in the release task.
D2. Rebuild the corpus. Only corpus/manifest.json may change, and only in generator_version. Report the diff.
D3. Republish the results the usual way. Never edit a file under results/ by hand. Push. The Linux tool job will fail at its comparison, because the harness version changed. Download the tool-observations artifact. observations.jsonl in the artifact must be byte-identical to the committed file. If it is not, stop and report. Copy the three artifact files into results/, regenerate the generated documents, commit and push. Report the diff of environment.json and of conda-packages.txt.
D4. pyproject.toml: set the description to "A public corpus of small VCF files with known defects, and a table of how real tools react to each one". Change the development status classifier to "Development Status :: 3 - Alpha".
D5. CHANGELOG.md: one heading "0.1.0" with the line "First public release." above the entries. Move the entries that now sit under "Unreleased" and under "0.0.1" below it. Keep an empty "Unreleased" heading at the top.
D6. docs/ROADMAP.md: remove the version labels from the four headings and keep their themes. Add a first line: "Version 0.1.0 is the first public release." Tick "Publish the website" only if step 0 showed the site live.
D7. docs/METHOD.md: add a section "Reproducing the results" with the exact commands: create the environment from tools/environment.yml, install the checkout, run observe with --require-clean-exit0 and --check results, then results, summary and site.
D8. README.md: add a section "How to reproduce the results" after "How to read a result". Two sentences and a link to the new METHOD section. A test checks that the version in the citation line equals the package version.
D9. Add docs/releases/0.1.0.md. It will become the text of the GitHub release. In this order: one sentence on what vcf-gauntlet is. The four counts with a link to the site. How to get and verify the corpus at the tag v0.1.0. The five points of the README's Limits section, word for word. The README's "How it was built" paragraph, word for word. How to cite, as in the README, followed by this sentence: "A DOI for this release is listed in the README once Zenodo has archived it." The licences. Add no interpretation of any result. A test checks the four counts against the catalogue and the results.
D10. AGENTS.md: add three standing rules. 19: Text from the results, the corpus or the catalogue is shown as recorded. Escape it for the output format and change nothing else. 20: Files under results/ come only from the hosted workflow's artifact. Never edit them by hand. 21: Never create a tag or a release unless the task says so in plain words. Record the decisions of parts A and C in docs/DECISIONS.md.

Do not create a tag or a release in this task.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main.

REPORT
Use the report format from AGENTS.md. Add: the results of step 0, the diffs asked for in D2 and D3, the file list of the built site with sizes, and what you measured for B7.
```
