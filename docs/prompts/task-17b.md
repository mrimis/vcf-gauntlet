```text
TASK 17b: answer on the replacement of the worker, and how Task 17 goes on

This prompt continues Task 17 on the branch task-17-browser-check. All rules of the prompt of Task 17 stay in force, apart from the four changes below. Save this prompt word for word as docs/prompts/task-17b.md, inside one fenced text block. Leave docs/prompts/task-17.md as it is.

THE ANSWER
You were right to stop. The prompt of Task 17 asked for two things that cannot both hold: no request after the loading, and a new worker after Stop and after a large file. The fault is in the prompt of the reviewer.

1. After Stop: yes. A new worker may ask for the files of the page again, with GET requests to the same site, with no query string and no body. A reload of the page does the same.
2. After a large file: no replacement at all. Remove that rule. The reviewer wrote it because the prototype kept growing in memory. The cause was in the prototype: it never released the links of earlier downloads. With that corrected, the reviewer ran four fix runs of a file with 1,000,000 records in one worker in Chrome. The peak stayed between 410 and 540 MB above the start in every run and did not grow from run to run. A few seconds after a run the browser had given most of it back. The page made no request during the four runs.

CHANGE 1: behaviour, in place of the rule about files larger than 20 MB in D4
The page keeps one worker. It replaces the worker only after Stop. Before the page shows a new result, it revokes the object URLs of the earlier downloads. The worker deletes its working files after every run.

CHANGE 2: the text under the heading "Your file stays on this computer", word for word
"This page reads the file here and does not upload it. The only requests it makes are downloads of its own program files from this site, about 7 MB on the first visit, and of the three small demo files. It asks for the program files when the page opens and again after Stop. It makes no request while it works on a file. The content policy of the page forbids every request to another site. A browser test of the project checks all of this on every change."

CHANGE 3: the first new rule of E7 in AGENTS.md, word for word
"The page check.html sends no data. Every request is a GET without a body and without a query string, to its own site, for one of its own program files or demo files. It makes no request while a run is working. A browser test checks it."

CHANGE 4: the third test of F2, in each browser
- Every request of the whole session is a GET to the local site, with no body and no query string, for one of the files of the page: check.html, style.css, app/check.js, app/worker.js, app/vcf_gauntlet.zip, the five runtime files, app/demo.vcf, corpus/reference.fa, corpus/reference.fa.fai, or favicon.ico, which a browser may ask for by itself.
- While data-state is working, no request is made.
- The demo button makes exactly three requests, all before its run starts.
- Apart from those three, no request follows the first state ready until Stop is pressed. The runs before Stop include one file of more than 20 MB.
- After Stop the page asks only for app/worker.js, app/vcf_gauntlet.zip and runtime files.
- One more test, in Chromium: an init script of the test records the calls of URL.createObjectURL and URL.revokeObjectURL. After a second result, every object URL of the first result is revoked.

HOW TASK 17 GOES ON
Make the four changes. Update docs/METHOD.md and the other documents where they describe the requests or the replacement of the worker. Then go on with F2 in Chromium, Firefox and WebKit, and with the rest of Task 17 as written: the five local checks, the commit, the push, the hosted checks, the pull request against main, and no merge. The rule of F2 for a browser that fails for a reason of its own stays.

REPORT
The report of Task 17, as its prompt asks. Add the list of requests of one whole browser session, with the state of the page at each request.
```
