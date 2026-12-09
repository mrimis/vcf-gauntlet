import json
from pathlib import Path

from vcf_gauntlet.cli import main
from vcf_gauntlet.results import write_results

ROOT = Path(__file__).resolve().parents[1]


def test_results_command_renders_all_cell_labels_legend_and_versions(tmp_path):
    directory = tmp_path / "results"
    directory.mkdir()
    statuses = [
        ("exit0", 0, "equals_input", "same as input"),
        ("exit0", 0, "equals_base", "clean base"),
        ("exit0", 0, "equals_clean_run", "as clean run"),
        ("exit0", 0, "core_input", "input variants"),
        ("exit0", 0, "core_base", "clean variants"),
        ("exit0", 0, "differs", "differs"),
        ("exit0", 0, "none", "ok"),
        ("nonzero", 7, "none", "exit 7"),
        ("signal", -15, "none", "signal 15"),
        ("timeout", None, "none", "timeout"),
    ]
    rows = []
    for i, (status, code, output, label) in enumerate(statuses):
        for op in ["beta", "gamma", "alpha"]:
            tool = "second reader" if op == "gamma" else "fake-reader"
            rows.append(
                {
                    "file": "base.vcf" if i == 0 else f"defects/VG{i:03d}-example.vcf",
                    "defect_id": f"VG{i:03d}" if i else None,
                    "operation": op,
                    "status": status,
                    "exit_code": code,
                    "output": output,
                    "warned": op == "beta",
                    "tool": tool,
                    "tool_version": f"{tool} 2.5",
                }
            )
    (directory / "observations.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in reversed(rows)), encoding="utf-8"
    )
    table = tmp_path / "nested" / "RESULTS.md"
    assert main(["results", "--in", str(directory), "--out", str(table)]) == 0
    raw = table.read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    lines = raw.decode("utf-8").splitlines()
    header = lines.index("| Corpus file | alpha | beta |")
    second = lines.index("| Corpus file | gamma |")
    assert lines.count("## fake-reader") == lines.count("## second reader") == 1
    assert (
        lines.index("## fake-reader")
        < header
        < lines.index("## second reader")
        < second
    )
    assert sum(line.startswith("| Corpus file |") for line in lines) == 2
    for i, (_, _, _, label) in enumerate(statuses):
        file = f"VG{i:03d}" if i else "base.vcf"
        assert lines[header + 2 + i] == f"| {file} | {label} | {label} (w) |"
        assert lines[second + 2 + i] == f"| {file} | {label} |"
    legend, versions = lines.index("## Legend"), lines.index("## Tool versions")
    assert header + len(statuses) < legend < versions
    for label in ("as clean run", "input variants", "clean variants", "(w)"):
        assert any(f"**{label}**:" in line for line in lines[legend:versions])
    assert all(
        "—" not in line and "–" not in line and " - " not in line for line in lines
    )
    assert "* **fake-reader**: fake-reader 2.5" in lines[versions:]
    assert "* **second reader**: second reader 2.5" in lines[versions:]


def test_published_results_match_observations(tmp_path):
    table = tmp_path / "RESULTS.md"
    write_results(ROOT / "results", table)
    assert table.read_bytes() == (ROOT / "docs" / "RESULTS.md").read_bytes()
