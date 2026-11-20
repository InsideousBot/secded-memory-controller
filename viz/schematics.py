"""Clean gate-level schematics: Yosys JSON -> netlistsvg. Run: .venv/bin/python viz/schematics.py
Needs: viz/tools (npm install netlistsvg --prefix viz/tools)."""
import json, re, subprocess
from pathlib import Path

VIZ = Path(__file__).parent
RTL = [str(VIZ.parent / "rtl" / f) for f in ("ecc_pkg.sv", "ecc_enc.sv", "ecc_dec.sv", "ecc_mem_ctrl.sv")]
TOPS = {"ecc_enc": "sch_enc", "ecc_dec": "sch_dec", "ecc_mem_ctrl": "sch_top"}
PARAMOD = re.compile(r"^\$paramod\\(\w+)\\.*$")  # $paramod\ecc_enc\DATA_W=s32'0..100000 -> ecc_enc

for top, out in TOPS.items():
    js = VIZ / f"{top}.json"
    subprocess.run(["yosys", "-q", "-p", f"read_verilog -sv {' '.join(RTL)}; hierarchy -top {top}; proc; opt -full; wreduce; clean -purge; write_json {js}"], check=True)
    d = json.load(open(js))
    d["modules"] = {PARAMOD.sub(r"\1", k): v for k, v in d["modules"].items()}
    for m in d["modules"].values():
        for c in m["cells"].values():
            c["type"] = PARAMOD.sub(r"\1", c["type"])
    json.dump(d, open(js, "w"))
    subprocess.run([str(VIZ / "tools/node_modules/.bin/netlistsvg"), str(js), "-o", str(VIZ / f"{out}.svg")], check=True)
    w, h = re.search(r'width="([\d.]+)" height="([\d.]+)"', (VIZ / f"{out}.svg").read_text()).groups()
    print(f"{out}.svg {w} x {h}")
