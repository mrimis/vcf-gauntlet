"""The form and instructions for the browser edition of the checker."""


def render_check_page(has_runtime: bool) -> str:
    status = (
        "This page needs JavaScript and a web server. If you opened it from a folder, use https://mrimis.github.io/vcf-gauntlet/check.html instead."
        if has_runtime
        else "This copy of the site was built without the Python runtime, so the page cannot run here. Use https://mrimis.github.io/vcf-gauntlet/check.html or the command line."
    )
    return f"""<div class="intro"><h1>Check your VCF in the browser</h1>
<p>Choose a VCF and press Check. The page looks for the 20 catalogued defects and prints the same report as the command line. The fixer then repairs what it can repair without changing a position, an allele or a genotype.</p></div>
<div class="check-files">
<label for="vcf-file">VCF file (.vcf, .vcf.gz or .vcf.bgz)</label>
<input id="vcf-file" type="file" accept=".vcf,.gz,.bgz" disabled>
<label for="reference-files">Reference FASTA and its .fai index (optional, choose both files)</label>
<input id="reference-files" type="file" multiple aria-describedby="reference-hint" disabled>
<p id="reference-hint">Seven of the 20 checks need the reference. The index is the file that samtools faidx writes.</p>
</div>
<div class="check-actions"><button type="button" id="check-button" disabled>Check</button>
<button type="button" id="fix-button" disabled>Fix what can be fixed</button>
<button type="button" id="stop-button" disabled>Stop</button>
<button type="button" id="demo-button" disabled>Try the demo file</button></div>
<p id="status" role="status">{status}</p>
<pre id="report" aria-label="Report" tabindex="0" data-exit=""></pre>
<div class="check-downloads"><a id="download-fixed" hidden download>Download the fixed file</a>
<a id="download-json" hidden download>Download the report as JSON</a></div>
<section><h2>Your file stays on this computer</h2>
<p>This page reads the file here and does not upload it. The only requests it makes are downloads of its own program files from this site, about 7 MB on the first visit, and of the three small demo files. It asks for the program files when the page opens and again after Stop. It makes no request while it works on a file. The content policy forbids every request to another site, for the page and for the worker that reads the file. A browser test of the project checks all of this on every change.</p></section>
<section><h2>Limits</h2>
<p>The page runs the same Python code as the command line, compiled for the browser, and it is slower. In the reviewer's test in Chrome a check took about two minutes for each gigabyte of unpacked text. The fixer keeps its working files in memory here, so the page fixes files of up to 100 MB of unpacked text. For larger files use the command line. The page stores nothing in the browser.</p></section>"""
