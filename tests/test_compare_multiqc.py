import json

import pytest
from compare_multiqc import main


@pytest.mark.parametrize(
    ("observed", "outcome", "diagnostics"),
    [
        ("sample\t1.0\tVG001\t\n", 0, "1 rows, 3 columns, 0 problems"),
        ("sample\t2\tVG001\t\n", 1, "sample found: wrote 1, read '2'"),
        ("", 1, "rows differ: ['sample']"),
    ],
)
def test_compare_multiqc_table(tmp_path, capsys, observed, outcome, diagnostics):
    source = tmp_path / "written_mqc.json"
    source.write_text(
        json.dumps(
            {
                "headers": {"found": {}, "result": {}, "VG002": {}},
                "data": {"sample.vcf.gz": {"found": 1, "result": "VG001"}},
            }
        ),
        encoding="utf-8",
    )
    table = tmp_path / "multiqc_vcf_gauntlet_table.txt"
    table.write_text("Sample\tfound\tresult\tVG002\n" + observed, encoding="utf-8")
    assert main([str(table), str(source)]) == outcome
    assert diagnostics in capsys.readouterr().out.splitlines()
