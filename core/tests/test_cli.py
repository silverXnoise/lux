from pathlib import Path

from lux.cli import main

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "bench-log.lux.yaml"


def test_validate_example(capsys):
    assert main(["validate", str(EXAMPLE)]) == 0
    assert capsys.readouterr().out.startswith("ok: Bench test")


def test_run_example_json_logs(capsys):
    assert main(["--log-format", "json", "run", str(EXAMPLE), "--duration", "0.2"]) == 0
    err = capsys.readouterr().err
    assert '"msg": "show starting"' in err and '"latency_ms"' in err


def test_bad_file(tmp_path, capsys):
    p = tmp_path / "bad.yaml"
    p.write_text("lux_show: 1\n")
    assert main(["validate", str(p)]) == 2
    assert "invalid show" in capsys.readouterr().err
