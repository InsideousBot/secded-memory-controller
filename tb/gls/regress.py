"""pytest entry: the SystemVerilog bench against gate netlists (Yosys generic gates; sky130 post-layout)."""
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent


@pytest.mark.parametrize("target", ["synth", "pnl"])
def test_gate_level(target):
    r = subprocess.run(["make", "-s", target, "SOAK=2000"], cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 0 and "TB RESULT: PASS" in r.stdout, r.stdout[-3000:] + r.stderr[-2000:]
