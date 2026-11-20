"""pytest entry: a short mutation smoke run so the campaign tooling cannot rot. The full campaign is
`python tb/mutate/run_mutants.py` (about 5 minutes); its report is tb/mutate/report.md."""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def test_mutation_smoke(tmp_path):
    r = subprocess.run([sys.executable, str(HERE / "run_mutants.py"), "--rtl", "6", "--gate", "6", "--soak", "200", "--out", str(tmp_path)],
                       cwd=HERE, capture_output=True, text=True, timeout=900)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    scores = [float(x) for x in re.findall(r"\| (\d+\.\d) % \|", r.stdout)]
    assert scores and min(scores) >= 50, r.stdout[-2000:]   # the bench must kill most of anything
