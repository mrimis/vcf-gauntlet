// Only the static modules are imported. Runtime data comes from the page, which
// retains it while this tab is open so a replacement worker can reuse the bytes.
import { loadPyodide } from "./pyodide/pyodide.mjs";
import createPyodideModule from "./pyodide/pyodide.asm.mjs";

let runtime;
let checker;
const vcfDir = "/chosen-vcf";
const refDir = "/chosen-reference";
const outputDir = "/output";
const reportPath = "/report.json";

async function initialize(data) {
    const root = new URL("./pyodide/", import.meta.url).href;
    const resources = new Map([
        [root + "pyodide.asm.wasm", [data.wasm, "application/wasm"]],
        [root + "python_stdlib.zip", [data.stdlib, "application/zip"]],
    ]);
    // Pyodide requests the Wasm and standard library through fetch. Only
    // these two in-memory responses are available to the Python worker.
    self.fetch = async (request) => {
        const resource = resources.get(request instanceof Request ? request.url : String(request));
        if (!resource) throw new Error("Unexpected runtime resource.");
        return new Response(resource[0], {headers: {"Content-Type": resource[1]}});
    };
    runtime = await loadPyodide({
        indexURL: root, packageBaseUrl: root, lockFileContents: data.lock, createPyodideModule,
    });
    resources.clear();
    const sitePackages = runtime.runPython("import sysconfig; sysconfig.get_path('purelib')");
    runtime.unpackArchive(data.program, "zip", {extractDir: sitePackages});
    checker = runtime.pyimport("vcf_gauntlet.browser");
    for (const path of [vcfDir, refDir, outputDir]) runtime.FS.mkdir(path);
    self.postMessage({type: "ready"});
}

function run({action, vcf, references, outputName}) {
    const fs = runtime.FS;
    const input = vcfDir + "/" + vcf.name;
    const output = outputDir + "/" + outputName;
    let referenceMounted = false;
    fs.mount(fs.filesystems.WORKERFS, {files: [vcf]}, vcfDir);
    try {
        if (action === "fix" && checker.unpacked_size_exceeds(input, 100_000_000)) {
            return {type: "limit"};
        }
        const args = [action, input];
        if (action === "fix") args.push("--out", output);
        if (references.length) {
            fs.mount(fs.filesystems.WORKERFS, {files: references}, refDir);
            referenceMounted = true;
            args.push("--reference", refDir + "/" + references[0].name);
        }
        args.push("--json", reportPath);
        const argv = runtime.toPy(args);
        let answer;
        try {
            answer = checker.run(argv);
            const [code, stdout, stderr] = answer.toJs();
            const message = {type: "result", code, stdout, stderr};
            if (code === 0 || code === 1) {
                message.json = fs.readFile(reportPath, {encoding: "utf8"});
                if (action === "fix") message.fixed = fs.readFile(output);
            }
            return message;
        } finally {
            answer?.destroy();
            argv.destroy();
        }
    } finally {
        fs.unmount(vcfDir);
        if (referenceMounted) fs.unmount(refDir);
        for (const path of [reportPath, output]) {
            if (fs.analyzePath(path).exists) fs.unlink(path);
        }
    }
}

self.onmessage = async ({data}) => {
    try {
        if (data.type === "initialize") {
            await initialize(data);
        } else {
            // run unmounts the inputs, releases its Python proxies and removes
            // the output files before a new result is visible to the page.
            const result = run(data);
            self.postMessage(result, result.fixed ? [result.fixed.buffer] : []);
        }
    } catch (error) {
        self.postMessage({type: "error", text: error.message});
    }
};
