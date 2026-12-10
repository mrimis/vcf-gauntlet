```text
TASK 17d: two tests that fit all three browsers

This prompt continues Task 17 on the branch task-17-browser-check. Pull request #15 is not merged. Do not merge it. Do not open a new pull request. Push new commits to the branch. The head of the branch must be commit d6e07b0 when you start. If it is not, stop and report. All rules of the prompts of Tasks 17, 17b and 17c stay in force, apart from the changes below. Save this prompt word for word as docs/prompts/task-17d.md, inside one fenced text block.

WHAT THE REVIEWER FOUND
You were right to stop. The page is not at fault. Two tests that the reviewer asked for do not fit two browsers. The reviewer installed the Playwright builds of Firefox 155 and WebKit 26.6 next to Chromium 158 and ran the site of commit d6e07b0 in all three.

The page, in each of the three browsers:
- All 42 checks and all 19 fixes gave the exit status, the report, the JSON and the downloaded bytes of the command line.
- The demo, the limit of 100 MB, Stop, a file that is not a VCF, a .vcf.gz input and the pairing of the reference files behaved as the prompts ask.
- Inside the own worker of the page, an XMLHttpRequest POST, a POST through the native fetch function and a WebSocket to a second local server were blocked. The second server recorded nothing.
- The local server of the page received no request while a file was processed.

Fault 1, Firefox. A dynamic import that the test tool runs inside a worker crashes the page. The reviewer saw the same crash for an import of a file of the own site, so the content policy is not the cause. The three other attempts ran in Firefox without a crash when each had its own evaluate call.

Fault 2, WebKit. WebKit reads the chosen files through blob addresses of the own origin, and the test tool reports each read as a request. The reviewer counted 2,159 such events in one session. None went on the wire. So the rule of Task 17c "allow one blob address for each start of a worker" cannot hold in WebKit. At commit d6e07b0 the test test_corpus_demo_and_network fails there for this reason. The hosted job did not show it, because it skipped WebKit after Firefox failed.

CHANGE 1: the test of the content policy, in each of the three browsers
1. Keep the attempts that the test tool runs inside the own worker of the page and in the page, but without the dynamic import inside the worker: XMLHttpRequest POST, native fetch POST and WebSocket in the worker, and all four in the page. Give each attempt its own evaluate call, so that a crash names its attempt. All fail. Keep the check that the address of the worker of the page starts with "blob:" and the origin of the page.
2. Add a probe that injects nothing into a worker. From the page, with page.evaluate, the test makes a second module worker from a blob URL, the way app/check.js makes the worker of the page. The source of that worker is test code. It runs these attempts itself and posts the results to the page:
- a dynamic import of app/pyodide/pyodide.mjs from the own site. It must complete. It shows that the probe can succeed.
- a dynamic import from the second server. It must fail.
- an XMLHttpRequest POST, a POST through WorkerGlobalScope.prototype.fetch and a WebSocket to the second server. All three must fail.
3. Two more blob module workers, made the same way. The first has a static import from the second server as its first line. It must fail to start. The second has a static import of app/pyodide/pyodide.mjs from the own site and then posts a message. It must start.
4. After all attempts the second server has recorded nothing.
The reviewer ran this probe in Chromium 158, Firefox 155 and WebKit 26.6 against the site of commit d6e07b0. In each, the two imports of the own file completed, every attempt against the second server failed, and the second server recorded nothing. The page still worked afterwards.

CHANGE 2: the test of the requests, in each of the three browsers
1. A request event for a blob address of the own origin is not a request to a site. The test checks that its method is GET and that it has no body, and counts nothing else about it. Remove the rule of one blob address for each start of a worker.
2. Add the count that does not depend on the browser. The local server that serves the site in the test records every request that reaches it: the method, the path with its query string, and the length of the body. The test asserts on this record: every request is a GET with no query string and no body for a path of the allowed list, and the server receives no request between the start and the end of any run. Keep the trace of the test tool with the state of the page as well.
3. After Stop a browser may ask for fewer files than Chromium does. WebKit asked for none in the test of the reviewer. The rule stays "only app/worker.js, app/vcf_gauntlet.zip and runtime files", and it has no lower bound.

CHANGE 3: the workflow
1. In the job "browser", the step of each browser runs even when the step of an earlier browser failed, and the job fails when any of them failed. One failing browser must not hide the two others.
2. Pin the version of Playwright in the workflow to the version that the hosted job used at commit d6e07b0. Say in CONTRIBUTING.md how to move to a newer one.

DOCUMENTS
docs/METHOD.md, section "The page in the browser": describe the tests as they now are. Say that the import attempts run in a second blob worker that the page makes, and why. Say that the server of the test counts what reaches it.

BEFORE YOU FINISH
Run the five local checks. Push to task-17-browser-check. Wait for the hosted checks on pull request #15 and report each job. Do not merge.

REPORT
Use the report format from AGENTS.md. Add, for each of the three browsers: the version, the result of every attempt of change 1 in the page, in the own worker and in the second worker, the number of requests that the second server recorded, the number of requests that the server of the site received in the whole session and during the runs, and the number of blob events that the test tool reported.
```
