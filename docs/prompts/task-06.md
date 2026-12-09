```text
TASK 6: the website and a public face for the project

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-06.md, inside one fenced text block.

STEP 0: close Task 5
1. Read the hosted checks on pull request #5. If all six passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Make your local main match origin/main. Create the branch task-06-site from it.

PART A: the site generator
A1. A new command "vcf-gauntlet site --results DIR --corpus DIR --out DIR" writes a static website. Standard library only. No JavaScript. No external font, script, stylesheet or image. Every page works when opened from the output folder without a server.
A2. Pages.
  - index.html. The pitch in two sentences. Four counts: defects, tools, operations, observations. A summary table with one row per defect: ID, title, category, spec_validity, and how many operations ended in each of these groups: non-zero exit, same as input, clean base, any other output class, and exit zero without a VCF output. Then one results table per tool as in docs/RESULTS.md, with the defect title beside each ID. Then the legend and the tool version lines. Each defect ID links to its page.
  - defects/<id>.html, one per defect. Title, category, spec_validity, repairable, needs_reference, summary, spec_note, and the sources as links. Links to download the defect VCF and the clean base. The lines that differ from the clean base, as a before and after listing of at most 12 lines each, followed by a count of the lines left out. Then every observation for this file: operation, the command steps with placeholders, tool version, status, exit code, output class, stderr tail and report head.
  - operations.html. For each operation: tool, version line and command steps.
  - about.html. What an observation is and what it is not, using the definitions in docs/METHOD.md. The licences. How to cite. Until a DOI exists, the citation line names the repository and the version.
A3. Copy the corpus files into the site under corpus/, so the download links work on the site itself.
A4. Safety and determinism. Escape every piece of text that comes from a tool, a corpus file or the catalogue. The same inputs give byte-identical output. Write no date and no absolute path into any page.
A5. Design.
  - It must read well on a phone. A wide table scrolls sideways inside its own box. Nothing else scrolls sideways.
  - Every output class and status has its own background tint and always shows its text label. Colour never carries meaning alone. Text contrast reaches WCAG AA in a light and a dark theme, chosen by prefers-color-scheme.
  - System fonts. A monospace font for commands and tool output. One stylesheet file. Body text no wider than about 70 characters.
  - Plain semantic HTML: lang="en", one h1 per page, th cells with scope, a skip link, and the same four-link navigation on every page.
A6. Tests. Two builds are byte-identical. Every defect has a page and every observation appears on its defect's page. A fake observation whose stderr holds "<script>" is rendered as text. Every internal link and anchor resolves to a file in the output. No link, script or img tag loads anything from another host. The counts on the index match the catalogue and the results.

PART B: publishing
B1. Add a workflow. On pull requests it builds the site and uploads it as an artifact named site-preview. On pushes to main it deploys the site to GitHub Pages. Read each action's newest major tag from its repository. Give the deploy job only the permissions it needs.
B2. Enable GitHub Pages for this repository with GitHub Actions as the source, through the GitHub CLI. If the call is refused, say so in your report. The owner will then switch it on by hand.
B3. With the GitHub CLI, set the repository description to "A public corpus of small VCF files with known defects, and a table of how real tools react to each one". Set the homepage to the site address. Add the topics vcf, bioinformatics, genomics, test-corpus, interoperability and reproducibility.
B4. The expected site address is https://mrimis.github.io/vcf-gauntlet/. Report the address that GitHub gives.

PART C: a public face for the repository
C1. Generated summary. "vcf-gauntlet summary --in DIR --out FILE" writes docs/SUMMARY.md with the same per-defect counts as the index page. A test fails when it is stale.
C2. README.md, rewritten for a first-time visitor, in this order: what it is in two sentences. The four counts with links to the site, the catalogue, the summary and the results. How to get and verify the corpus. How to read a result, in three sentences, with a link to docs/METHOD.md. How to add a tool, with a link to CONTRIBUTING.md. Limits. How it was built. Related work. How to cite. Licences. A test checks that the four counts in the README match the catalogue and the results.
C3. The Limits section makes exactly these points: The reference is a synthetic mini-genome with human-like contig names. There are three samples and one clean base. Each cell is one command on one file with one tool version. An exit status or an output comparison is an observation and not a verdict on a tool. A tool with built-in knowledge of the human genome may treat these synthetic coordinates in a special way.
C4. The "How it was built" section says exactly this: The defect definitions and the prompts were written by Anthropic's Claude. The code was written by OpenAI Codex from those prompts, which are stored in docs/prompts. Claude reviewed every change, checked each defect file against an independent construction and reran the tools before each merge. Mrinal Mishra set the direction, approved each step and is responsible for the content.
C5. CONTRIBUTING.md: how to propose a defect (one condition, a rule that a script can apply to the clean base, and sources for any statement about the specification), how to add an operation (an entry in tools/operations.toml and a pinned package in tools/environment.yml), how results are republished, and the rule that the project records observations and never verdicts.
C6. CITATION.cff: title "vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour". type dataset. One author: family-names Mishra, given-names Mrinal, orcid https://orcid.org/0000-0001-6581-1726. No affiliation. repository-code https://github.com/mrimis/vcf-gauntlet. url: the site address. license CC-BY-4.0. An abstract of two neutral sentences that also says the code is under MIT. keywords: VCF, variant call format, test corpus, interoperability, bioinformatics, genomics. Keep the version as it is. A test reads the version line and checks that it equals the package version.
C7. pyproject.toml: add project URLs for the site and the repository, keywords and classifiers. Do not change the version.
C8. Update docs/ROADMAP.md and CHANGELOG.md. Add no interpretation of any result anywhere.

Do not create a release or a tag in this task.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main.

REPORT
Use the report format from AGENTS.md. Add the site address, whether Pages was enabled, and the file list of the built site with sizes.
```
