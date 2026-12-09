# Contributing to vcf-gauntlet

## Propose a defect

Describe one condition and give a rule that a script can apply to the clean base. Identify the exact lines or fields that may change and say how an independent comparison can prove that everything else stays the same. Cite a specification URL for each statement about VCF requirements. Describe whether the file is valid on its own, whether checking the condition needs the reference, and whether a repair can recover the clean base. [Catalogue and repair definitions](docs/METHOD.md)

An accepted case gets a new permanent ID, a TOML file in `catalogue/defects/`, one injector in `src/vcf_gauntlet/defects/` and a test that checks the result independently of the injector. Generate the VCF, its manifest row and the catalogue table from the repository root.

```sh
vcf-gauntlet build --out corpus
vcf-gauntlet catalogue --out docs/CATALOGUE.md
vcf-gauntlet verify corpus
```

## Add an operation

Add a `[[operation]]` entry to `tools/operations.toml`, with an operation ID, tool name, version command, ordered argument lists and output mode. Use the placeholders `{input}`, `{reference}`, `{tools}` and `{workdir}` where appropriate. Declare whether the output is a VCF on stdout, a named file or no VCF. Pin the package that supplies the executable in `tools/environment.yml`. Operations for an existing tool can share its pin. [Configured operations](tools/operations.toml) · [Hosted environment](tools/environment.yml)

## Republish the observations

The hosted Linux job runs each operation on each VCF in the pinned environment. It checks that independent executions agree, requires every clean-base operation to exit zero, and uploads the observations, environment metadata and package list as the `tool-observations` artifact. The job compares the fresh observations and environment JSON with the committed files. [Hosted workflow](.github/workflows/ci.yml)

When an intended change updates the results, review the artifact and copy its three files into `results/`. Regenerate the summary and results tables before pushing the updated files.

```sh
vcf-gauntlet summary --in results --out docs/SUMMARY.md
vcf-gauntlet results --in results --out docs/RESULTS.md
```

Update the four counts in the README if coverage changed. The following hosted run checks the committed data against fresh observations. The project records observations and never verdicts. Describe the command, file, version, status and output comparison so readers can evaluate a result for their own use.
