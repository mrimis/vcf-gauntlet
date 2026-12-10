const byId = (id) => document.getElementById(id);
const main = byId("main");
const vcfInput = byId("vcf-file");
const refInput = byId("reference-files");
const checkButton = byId("check-button");
const fixButton = byId("fix-button");
const stopButton = byId("stop-button");
const demoButton = byId("demo-button");
const report = byId("report");
const downloadJson = byId("download-json");
const downloadFixed = byId("download-fixed");

let worker;
let program;
let available = false;
let fixable = false;
let action;
let outputName;

function references() {
    const files = Array.from(refInput.files);
    if (!files.length) return [];
    const fasta = files.find((file) => !file.name.endsWith(".fai"));
    const index = files.find((file) => file.name === fasta?.name + ".fai");
    return files.length === 2 && fasta && index ? [fasta, index] : null;
}

function state(value, message) {
    main.dataset.state = value;
    byId("status").textContent = message;
    const working = value === "working";
    const idle = available && !working && value !== "loading";
    checkButton.disabled = !idle || !vcfInput.files.length || !references();
    fixButton.disabled = checkButton.disabled || !fixable;
    demoButton.disabled = !idle;
    stopButton.disabled = !working;
    vcfInput.disabled = refInput.disabled = !idle;
}

function clearReport() {
    report.textContent = "";
    report.dataset.exit = "";
    for (const link of [downloadJson, downloadFixed]) {
        if (link.hasAttribute("href")) URL.revokeObjectURL(link.href);
        link.removeAttribute("href");
        link.hidden = true;
    }
}

function download(link, filename, data, type) {
    link.href = URL.createObjectURL(new Blob([data], {type}));
    link.download = filename;
    link.hidden = false;
}

async function fetched(path, signal) {
    const url = new URL(path, import.meta.url);
    const response = await fetch(url, {mode: "same-origin", redirect: "error", signal});
    if (!response.ok) throw new Error("Could not load " + url.pathname + ".");
    return response;
}

function startWorker() {
    available = false;
    worker?.terminate();
    worker = undefined;
    let next;
    let bootstrapUrl;

    function releaseBootstrap() {
        if (bootstrapUrl) {
            URL.revokeObjectURL(bootstrapUrl);
            bootstrapUrl = undefined;
        }
    }

    function failed(message) {
        releaseBootstrap();
        if (worker !== next) return;
        next?.terminate();
        worker = undefined;
        available = false;
        state("error", message || "Could not start the checker.");
    }

    try {
        // A blob worker inherits this page's CSP. The import stays relative
        // to check.js so the same site also works under a path prefix.
        const moduleUrl = new URL("./worker.js", import.meta.url).href;
        const source = "import " + JSON.stringify(moduleUrl) + ";\n";
        bootstrapUrl = URL.createObjectURL(new Blob([source], {type: "text/javascript"}));
        next = new Worker(bootstrapUrl, {type: "module"});
        worker = next;
        next.onerror = (event) => failed(event.message);
        next.onmessage = ({data}) => {
            if (worker !== next) return;
            if (data.type === "ready") {
                releaseBootstrap();
                available = true;
                state("ready", "Ready.");
            } else if (available) {
                finish(data);
            } else {
                failed(data.text);
            }
        };
        next.postMessage({type: "initialize", ...program});
    } catch (error) {
        failed(error.message);
    }
}

function finish(data) {
    if (data.type === "limit") {
        state("error", "This file has more than 100 MB of unpacked text. Use the command line for it: vcf-gauntlet fix " + vcfInput.files[0].name + " --out " + outputName);
        return;
    }
    if (data.type === "error") {
        state("error", data.text);
        return;
    }
    report.textContent = data.stdout;
    report.dataset.exit = String(data.code);
    if (data.code !== 0 && data.code !== 1) {
        state("error", data.stderr.trimEnd());
        return;
    }
    download(downloadJson, vcfInput.files[0].name + "." + action + ".json", data.json, "application/json");
    if (action === "check") {
        fixable = JSON.parse(data.json).defects.some((item) => item.status === "found" && item.fixable);
    } else {
        download(downloadFixed, outputName, data.fixed, "application/octet-stream");
    }
    state("done", action === "check" ? "Check finished." : "Fix finished.");
}

function selectFiles() {
    clearReport();
    fixable = false;
    if (!references()) {
        state("error", "Choose the FASTA and its .fai index together.");
    } else {
        state("ready", "Ready.");
    }
}

function run(chosenAction) {
    const vcf = vcfInput.files[0];
    const chosenRefs = references();
    if (!vcf || !chosenRefs) return;
    action = chosenAction;
    clearReport();
    if (action === "check") fixable = false;
    const compression = vcf.name.match(/\.(?:gz|bgz)$/i)?.[0] ?? "";
    const stem = vcf.name.slice(0, vcf.name.length - compression.length).replace(/\.vcf$/i, "");
    outputName = stem + ".fixed.vcf" + compression.toLowerCase();
    state("working", (action === "check" ? "Checking " : "Fixing ") + vcf.name + ".");
    worker.postMessage({action, vcf, references: chosenRefs, outputName});
}

async function demo() {
    clearReport();
    fixable = false;
    state("loading", "Loading the demo files.");
    const controller = new AbortController();
    try {
        const files = await Promise.all(["./demo.vcf", "../corpus/reference.fa", "../corpus/reference.fa.fai"].map(async (path) => {
            const response = await fetched(path, controller.signal);
            return new File([await response.blob()], path.split("/").pop());
        }));
        const vcf = new DataTransfer();
        vcf.items.add(files[0]);
        vcfInput.files = vcf.files;
        const refs = new DataTransfer();
        refs.items.add(files[1]);
        refs.items.add(files[2]);
        refInput.files = refs.files;
        run("check");
    } catch (error) {
        controller.abort();
        state("error", error.message);
    }
}

vcfInput.addEventListener("change", selectFiles);
refInput.addEventListener("change", selectFiles);
checkButton.addEventListener("click", () => run("check"));
fixButton.addEventListener("click", () => run("fix"));
demoButton.addEventListener("click", demo);
stopButton.addEventListener("click", () => {
    clearReport();
    fixable = false;
    available = false;
    state("stopped", "Stopped.");
    startWorker();
});

async function load() {
    state("loading", "Loading the checker. The first visit downloads about 7 MB.");
    const bytes = async (name) => (await fetched(name)).arrayBuffer();
    const [wasm, stdlib, lock, zip] = await Promise.all([
        bytes("./pyodide/pyodide.asm.wasm"), bytes("./pyodide/python_stdlib.zip"),
        fetched("./pyodide/pyodide-lock.json").then((response) => response.json()),
        bytes("./vcf_gauntlet.zip"),
    ]);
    program = {wasm, stdlib, lock, program: zip};
    startWorker();
}

load().catch((error) => state("error", error.message));
