```text
TASK 17: the page "Check your VCF in the browser"

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-17.md, inside one fenced text block. Create no tag and no release. Do not change the version, corpus/, examples/ or results/. Do not install bioinformatics tools on this machine. Real tools run only in the hosted workflow, on ubuntu-latest.

STEP 0: close Task 16
1. Read the hosted checks on pull request #14. If every job that ran passed, squash-merge it and delete its branch. Skip this if it is already merged. If a job ran and failed, stop and report. Rule 17 covers a macOS job that got no runner.
2. Wait for the checks and the Website workflow on main. Then fetch https://mrimis.github.io/vcf-gauntlet/repairs.html. It must return HTTP 200 and hold the text "On the defect file". Report what you find.
3. Make your local main match origin/main. Create the branch task-17-browser-check from it.

WHY
A reader should be able to try the checker in ten seconds, with nothing to install. This task adds one page to the site. It runs the same Python code as the command line, inside the browser, with Pyodide. The file of the reader never leaves the computer. A browser test proves both claims on every change: the page prints the same report as the command line for every corpus file, and it sends nothing.

WHAT THE REVIEWER TESTED BEFORE WRITING THIS
The reviewer built a prototype of this page and ran it in Chrome 158 against the command line. Use these facts. Do not spend time finding them again.
1. Pyodide 314.0.8 (Python 3.14.2) runs the package of Task 16b unchanged, apart from A2. The module sqlite3 is built in. No package is installed at run time.
2. The runtime is five files from the npm package: pyodide.mjs, pyodide.asm.mjs, pyodide.asm.wasm, python_stdlib.zip and pyodide-lock.json. Together 13,530,536 bytes. GitHub Pages sends about 6.4 MB for them, with its own compression.
3. In Pyodide os.link does not exist. The fixer stops there with AttributeError. A2 fixes that.
4. unpackArchive takes an ArrayBuffer or a Uint8Array. With the format "zip" and extractDir set to the site-packages folder, the package is importable and finds its data files.
5. In a module worker, FS.mount with FS.filesystems.WORKERFS and the option files (a list of File objects) makes the chosen files readable in Python without a copy. The reference needs the FASTA and its .fai file in the same mounted folder.
6. This content policy works, with no unsafe-eval: default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'
7. Under this policy a browser test cannot pass a string of code to wait_for_function. Wait for selectors and attributes instead.
8. GitHub Pages serves .mjs as text/javascript and .wasm as application/wasm.
9. Results of the prototype: 84 runs (21 corpus files, with and without the reference, check and fix) gave the same exit status, report text, stderr line, JSON and output bytes as the command line. The page made 9 requests while it loaded and none while it worked.
10. Speed in Chrome on a machine with 2 CPU cores: ready in about 2.5 seconds from a local server. A file with 1,000,000 records and 47 MB of text: check 6 seconds, fix 19 to 25 seconds with about 0.5 GB of memory. A file of 238 MB: check 25 seconds, fix 160 seconds with about 1.2 GB of memory.

PART A: three changes to the Python code

A1. A signal that the process was started to ignore stays ignored. The review of Task 16b found this with a real test: "nohup vcf-gauntlet fix" and then a hangup signal. On main the run ignores the signal and ends with status 0 and its output. On the branch of Task 16b it stops with status 129 and writes nothing, because the command puts its handler over an inherited SIG_IGN. The fault was in the prompt of the reviewer, which did not name this case. Change it: install the handler for a signal only when the present handler of that signal is not SIG_IGN. Tests, in process: with SIGHUP set to SIG_IGN before main runs, the handler of SIGHUP is SIG_IGN while check_file runs and after main returns. The same for SIGINT, and the same for the fix command. Skip a signal that the platform does not have. The tests of Task 16b for the handlers still pass. The reviewer tests nohup for real.

A2. When os.link does not exist, the fixer publishes OUT by the copy path of Task 16, as it does when the hard link fails. A test removes os.link and finds OUT written, correct and verified.

A3. A new module vcf_gauntlet/browser.py with two functions, both tested natively.
- run(args): runs the command line in process with the given list of arguments. It returns the exit status, the text of stdout and the text of stderr. It never raises SystemExit.
- unpacked_size_exceeds(path, limit): reads the VCF the way the checker reads it, plain or gzip, and returns True as soon as the unpacked text is longer than limit bytes.
A test finds that run gives the status, stdout and stderr of the command line for every corpus file, for check and for fix.

PART B: the runtime files

B1. src/vcf_gauntlet/web/pyodide.toml pins the runtime. It is a data file of the package, so the wheel carries it, and it is the only place that holds these values. Its content:
version = "314.0.8"
url = "https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz"
sha256 = "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb"
[files]
"pyodide.mjs" = "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70"
"pyodide.asm.mjs" = "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972"
"pyodide.asm.wasm" = "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329"
"python_stdlib.zip" = "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28"
"pyodide-lock.json" = "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010"
The archive has 6,487,361 bytes. The five files sit in its folder "package".

B2. tools/fetch_pyodide.py --out DIR reads the table of B1, downloads the archive, checks its SHA-256, takes the five files out of it, checks each SHA-256 and writes them to DIR. On any mismatch it writes nothing and ends with status 1 and one line that names the file. It uses the standard library only. It is not part of the wheel. The package itself gets no code that opens a network connection.

B3. Never commit the runtime files. Add the folder that you use for them to .gitignore. The licence of Pyodide is MPL-2.0. The site carries a notice file, see C4.

PART C: what the site builder adds

C1. "vcf-gauntlet site" gains the option "--runtime DIR". The page check.html and its files are built with and without it.

C2. app/vcf_gauntlet.zip: every file of the folder vcf_gauntlet as the wheel holds it, with its data folders. The dist-info folder is left out. Sort the names. Give every entry the time 1980-01-01 00:00:00 and the mode 0644. Two builds give the same bytes. The checker-wheel job compares the files in this zip with the files of the built wheel, names and bytes.

C3. app/demo.vcf: the injectors of VG015, VG013, VG019, VG004 and VG008, applied in this order to the clean base with the reference of the corpus. It has 3,138 bytes and the SHA-256 f483f8120c9e0315ed13fc629eacd5f5c7d0a76d1b3b643c2b0d987583fd6566. With the reference the check finds VG004, VG008, VG013, VG015 and VG019. The fixer repairs four of them in one rewrite and leaves VG015. Its output is the corpus file of VG015, byte for byte. A test checks all of this.

C4. With --runtime DIR the builder checks the five files against the table of B1 and copies them to app/pyodide/. A wrong or missing file stops the build with one line. It also writes app/pyodide/NOTICE.txt with this text: "Pyodide 314.0.8. Licence: Mozilla Public License 2.0. Source: https://github.com/pyodide/pyodide. These files are unchanged copies from https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz."

C5. The scripts of the page are static files of the package. In the site they are app/check.js for the page and app/worker.js for the worker. Both are module scripts. They hold no address of another site.

C6. The site has 63 files without the runtime and 69 with it.

PART D: the page check.html

D1. The page uses the header, the menu, the footer and the stylesheet of the site. It is the only page with the content policy of fact 6, as a meta element. It has no inline script and no inline style.

D2. Elements. The browser tests and the reviewer find them by these ids.
- vcf-file: a file input. Label: "VCF file (.vcf, .vcf.gz or .vcf.bgz)".
- reference-files: a file input that takes several files. Label: "Reference FASTA and its .fai index (optional, choose both files)". Hint under it: "Seven of the 20 checks need the reference. The index is the file that samtools faidx writes."
- check-button: "Check". fix-button: "Fix what can be fixed". stop-button: "Stop". demo-button: "Try the demo file".
- status: one line of text, with role status.
- report: a pre element for the report text, with the attribute data-exit that holds the exit status of the last run.
- download-fixed: a link "Download the fixed file". download-json: a link "Download the report as JSON".
- The main element carries data-state with one of: loading, ready, working, done, stopped, error.

D3. Texts, word for word.
- Heading: "Check your VCF in the browser".
- Opening: "Choose a VCF and press Check. The page looks for the 20 catalogued defects and prints the same report as the command line. The fixer then repairs what it can repair without changing a position, an allele or a genotype."
- Heading "Your file stays on this computer", and under it: "This page reads the file here and does not upload it. It loads its program once, about 7 MB. After that it makes no request, except for the three small files of the demo. The content policy of the page forbids every request to another site. A browser test of the project checks this on every change."
- Heading "Limits", and under it: "The page runs the same Python code as the command line, compiled for the browser, and it is slower. In the reviewer's test in Chrome a check took about two minutes for each gigabyte of unpacked text. The fixer keeps its working files in memory here, so the page fixes files of up to 100 MB of unpacked text. For larger files use the command line. The page stores nothing in the browser."
- Status while loading: "Loading the checker. The first visit downloads about 7 MB." When ready: "Ready." While working: "Checking {file name}." or "Fixing {file name}." After a run: "Check finished." or "Fix finished." After Stop: "Stopped."
- The static text of the status element, before any script runs: "This page needs JavaScript and a web server. If you opened it from a folder, use https://mrimis.github.io/vcf-gauntlet/check.html instead."
- In a build without --runtime the page holds no script, and the status reads: "This copy of the site was built without the Python runtime, so the page cannot run here. Use https://mrimis.github.io/vcf-gauntlet/check.html or the command line."
- A file above the limit of the fixer: "This file has more than 100 MB of unpacked text. Use the command line for it: vcf-gauntlet fix {file name} --out {output name}"
- Only one of the two reference files chosen: "Choose the FASTA and its .fai index together."
The last four texts appear in the status element.

D4. Behaviour.
- Check runs "check FILE", with "--reference FASTA" when both reference files are chosen, and with "--json". The report element shows stdout as the command line prints it. After a run with status 0 or 1 the state is done. A status 2 shows the stderr line in the status element and sets data-state to error.
- Fix is enabled after a check that found at least one defect with fixable true, and only then. Choosing another file disables it until the next check. It first applies the limit of 100,000,000 bytes of unpacked text with unpacked_size_exceeds of A3. Then it runs "fix FILE --out NAME", with the reference when given, and with "--json". NAME is the name of the VCF with ".fixed" before ".vcf". The output is BGZF when the name of the VCF ends in .gz or .bgz. The report element shows the fix report. download-fixed gives the bytes of the output under NAME.
- Stop ends the worker and starts a new one. The page is ready again without a reload.
- The demo button loads app/demo.vcf and the two reference files of the corpus from the site and runs the check.
- After a run on a VCF file larger than 20 MB the page replaces the worker, so that the memory of the run is given back.
- All buttons but Stop are disabled while a run is working. Stop is enabled only then.
- The page stores nothing: no cookie, no local storage, no cache of its own.

D5. Small screens. At a width of 320 pixels nothing but the report element scrolls sideways. The report element wraps long lines.

PART E: links and documents

E1. The menu gets a sixth link, "Check", to check.html, directly after "Overview".
E2. Front page. The paragraph of entry links under the opening gets a new first link, "Check a VCF in your browser", to check.html. The section check gets, directly under its heading, the sentence "You can run the check in your browser, with nothing to install." and the link "Check your VCF in the browser".
E3. Usage guide, both editions, section "Check your own VCF": the same sentence and link directly under the heading. The Markdown edition links to https://mrimis.github.io/vcf-gauntlet/check.html.
E4. README.md: directly under the first paragraph, this line: "Try it in the browser, with nothing to install: [Check your VCF](https://mrimis.github.io/vcf-gauntlet/check.html). The file stays on your computer."
E5. docs/METHOD.md gets a section "The page in the browser": what the page loads, the pinned runtime with its address and the six SHA-256 values, how the builder checks them, the content policy, what the browser tests compare, and the numbers of fact 10 with the words "measured by the reviewer on 2026-12-10 in Chrome 158 with 2 CPU cores".
E6. CONTRIBUTING.md: how to move to a new version of the runtime. CHANGELOG.md under "Unreleased", with one line for A1. docs/ROADMAP.md: add and tick "Check and fix a VCF in the browser." The About page names Pyodide with its version and its licence, MPL-2.0, and links to https://pyodide.org.
E7. AGENTS.md, two new rules, numbered after the last rule, word for word:
"The page check.html sends no data. Every request is a GET to its own site, and none follows the loading except for the demo files. A browser test checks it."
"Runtime files of other projects are never committed. They are fetched from the pinned address and checked against the pinned SHA-256 values."

PART F: tests

F1. Local tests, part of the five checks, with no network and no browser: part A, B2 with a stand-in archive served from a local folder, C2, C3, C4 with stand-in files and a stand-in table, the ids and texts of part D in the built page, the policy string, the absence of inline script and style, the two builds without the runtime, and the links of part E. One more test unpacks app/vcf_gauntlet.zip into an empty folder, runs the check of the VG015 file with only that folder on the Python path and finds the report of the checkout.

F2. Browser tests, in tests/browser, run with Playwright in a new hosted job "browser" on ubuntu-latest, in Chromium, Firefox and WebKit. They are not part of the five local checks, and plain "pytest" skips them. You may install Playwright with Chromium in the virtual environment of the project to run them on this machine. The job fetches the runtime with B2, builds the site with --runtime, serves it from a local port and runs:
- In each of the three browsers: the page reaches the state ready. For every corpus file, with and without the reference: Check gives the exit status and the report of "vcf-gauntlet check", and the JSON of download-json equals the JSON of the command line. The Fix button is enabled exactly when the JSON of the command line holds a found defect with fixable true. Where it is enabled, Fix gives the exit status and the report of "vcf-gauntlet fix", and download-fixed gives the bytes of its output.
- In each browser: the demo button gives the findings of C3, and the fixed demo file is the corpus file of VG015.
- In each browser: every request of the whole session is a GET to the local site and has no body. After the state ready, no request is made until the demo button is pressed, and that button makes exactly three.
- In Chromium: a file that is not a VCF shows the stderr line of the command line. A VCF of 101 MB that the test generates shows the line of the limit after Fix. Stop during the check of that file gives "Stopped." and then the state ready, and a check of a corpus file works after it. A .vcf.gz input gives a BGZF download that gzip can read.
- In Chromium: a site built without --runtime shows its line and loads no script.
- In Chromium, at a width of 320 pixels: no element but the report scrolls sideways.
If one browser fails for a reason in that browser and not in the page, stop and report with the console output. Do not remove a browser from the tests.

F3. The Website workflow fetches the runtime with B2 and builds with --runtime, for the preview and for the deployment.

F4. All earlier tests still hold. Change a test of an earlier task only where this task changes the text that it checks.

BEFORE YOU FINISH
Run the five local checks. Push. Wait for the hosted checks and report each job. Open a pull request against main. Do not merge it.

REPORT
Use the report format from AGENTS.md. Add the result of step 0, the file list of the built site with the runtime and with sizes, the SHA-256 of app/vcf_gauntlet.zip and of app/demo.vcf, the result of the browser job for each of the three browsers with the number of runs, and the time that the job took.
```
