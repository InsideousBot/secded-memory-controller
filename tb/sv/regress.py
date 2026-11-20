"""pytest entry: the SystemVerilog lab bench on both simulators (short soak; make SOAK=... for long)."""
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent


@pytest.mark.parametrize("target", ["verilator", "icarus"])
def test_sv_bench(target):
    r = subprocess.run(["make", "-s", target, "SOAK=3000"], cwd=HERE, capture_output=True, text=True)
    assert r.returncode == 0 and "TB RESULT: PASS" in r.stdout, r.stdout[-3000:] + r.stderr[-2000:]
