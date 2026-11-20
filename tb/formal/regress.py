"""pytest entry: Yosys SAT proofs of the code (combinational) and the controller protocol (k-induction)."""
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent


@pytest.mark.parametrize("target", ["code", "ctrl"])
def test_formal(target):
    r = subprocess.run(["make", "-s", target], cwd=HERE, capture_output=True, text=True)
    log = (HERE / f"{target}.log").read_text()
    assert r.returncode == 0 and "SUCCESS!" in log, log[-3000:]
