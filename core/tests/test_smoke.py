import pytest

import lux
from lux.cli import main


def test_version():
    assert lux.__version__ == "0.0.1"


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "lux 0.0.1" in capsys.readouterr().out
