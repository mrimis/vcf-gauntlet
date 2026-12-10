```text
TASK 11: three fixes in pull request #9

Read AGENTS.md first. All standing rules apply. Save this prompt word for word as docs/prompts/task-11.md, inside one fenced text block. Work on the branch task-10-adopt and add to pull request #9. Do not merge it. Create no tag and no release. Do not change the version, corpus/, results/ or examples/.

1. Field lists on phones. On use.html the first column of the observation field table is 325 px wide at a screen width of 390 px and stays in view, so the Meaning column cannot be read. In the HTML edition, render the three field lists as description lists instead of tables: one dl per list with the ids manifest-fields, catalogue-fields and observation-fields, one div per field, the field name in a dt and its meaning in a dd. On wide screens the name and the meaning sit side by side. On screens up to 43rem wide the name sits on its own line with the meaning below it, both at the full width of the page column. A long field name may wrap. Check at 390 px and at 320 px in both themes: no field list scrolls sideways, every meaning is fully visible and the page has no sideways scrolling. The Markdown edition keeps its tables. The other tables of the site keep their present behaviour. Update the tests to the new markup.
2. tests/test_examples.py passes maxsplit to re.split by position. Python 3.13 and later print a DeprecationWarning for that. Pass it by keyword. Run pytest under the newest Python you have and report that it prints no warning.
3. Zenodo labels the release "v0.1.0". In the "Get the corpus" section write "select version v0.1.0", taken from LATEST_RELEASE.

BEFORE YOU FINISH
Regenerate docs/USAGE.md. Run the five local checks. Push. Wait for the hosted checks and report each job. Leave the pull request open.

REPORT
Use the report format from AGENTS.md. Add the measurements of fix 1 and the file list of the built site with sizes.
```
