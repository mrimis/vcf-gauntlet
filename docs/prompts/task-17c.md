```text
TASK 17c: the worker under the content policy of the page

This prompt continues Task 17 on the branch task-17-browser-check. Pull request #15 is not merged. Do not merge it. Do not open a new pull request. Push new commits to the branch. The head of the branch must be commit 975399a when you start. If it is not, stop and report. All rules of the prompts of Task 17 and Task 17b stay in force, apart from the changes below. Save this prompt word for word as docs/prompts/task-17c.md, inside one fenced text block.

WHY
The review of pull request #15 passed every check of Tasks 17 and 17b. In Chrome 158 the reviewer found the same exit status, report, JSON and downloaded bytes as the command line for all 42 checks and 19 fixes, 16 plain GET requests in a whole session, none while a file was processed, and no growth of memory over four large fix runs.

The review also found one fault in what the reviewer asked for. A content policy in a meta element covers the page. It does not cover a worker that is loaded from a file of the site. Such a worker takes its policy from the HTTP headers of its own file, and GitHub Pages sends none. The reviewer ran code inside the worker of the page, with a second local server on another port as the other site. An XMLHttpRequest POST, a POST through the fetch function of the prototype, a dynamic import and the opening request of a WebSocket all reached that server. From the page itself all four were blocked. The package makes no such request, so no file leaves the computer today. But the page says that its content policy forbids every request to another site, and for the worker, which reads the file, the browser does not enforce that yet.

THE CHANGE
The reviewer tested this change on a copy of the built site in Chrome 158. The page still gave the results of the command line for all 42 checks and 19 fixes. From inside the worker all four attempts were blocked, and the other server recorded nothing.

1. app/check.js starts the worker from a blob URL. The blob is a module with one line: an import of app/worker.js by its absolute address. A worker that starts from a blob URL takes the content policy of the page that made it. app/worker.js stays as it is, with its own relative imports. Revoke the blob URL when the worker reports ready, and when it fails.
2. The policy of the page becomes, word for word:
default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'
Chrome checks the imports of a module worker against worker-src. With "worker-src blob:" alone the worker did not start in the test of the reviewer, so 'self' stays.

TEXTS
1. Under the heading "Your file stays on this computer", replace the sentence "The content policy of the page forbids every request to another site." with: "The content policy forbids every request to another site, for the page and for the worker that reads the file." The rest of the paragraph stays.
2. Rule 23 in AGENTS.md, word for word: "The page check.html sends no data. Every request is a GET without a body and without a query string, to its own site, for one of its own program files or demo files. It makes no request while a run is working. The worker that reads the file runs under the content policy of the page. A browser test checks it."
3. docs/METHOD.md, section "The page in the browser": the new policy string, and why the worker starts from a blob URL. Add this sentence where the section says what the tests compare: "For a BGZF output the tests compare the unpacked text, because the compressed bytes depend on the zlib library of the Python that wrote them." The reviewer saw this: native Python with zlib-ng and Pyodide with zlib 1.3.1 wrote BGZF files of 834 and 837 bytes with the same text.

TESTS
1. Local: the built page holds the new policy string. The tests that hold the old string change with it.
2. Browser, in Chromium, Firefox and WebKit. The test starts a second local server on another port. It records every request that it gets and answers with status 200 and the header "Access-Control-Allow-Origin: *". After the page is ready, the test runs code inside the worker of the page, through the workers of the Playwright page. The code tries four things against the second server: an XMLHttpRequest POST with a body, a POST through the fetch function that the prototype chain of the worker scope holds, a dynamic import, and a WebSocket. All four fail, and the second server has recorded nothing. The test runs the same four attempts from the page, with the same result.
3. The test of the requests: a blob URL of the own origin of the page is not a request to a site. Allow one for each start of a worker, and nothing else that is new.
4. If a browser does not let the test run code inside the worker, or does not give the worker the policy of the page, stop and report with the console output. Do not remove a browser from the tests.

All other behaviour stays. The site still has 69 files with the runtime and 63 without it.

BEFORE YOU FINISH
Run the five local checks. Push to task-17-browser-check. Wait for the hosted checks on pull request #15 and report each job. Do not merge.

REPORT
Use the report format from AGENTS.md. Add, for each of the three browsers, the result of each of the four attempts from inside the worker and from the page, and the number of requests that the second server recorded.
```
