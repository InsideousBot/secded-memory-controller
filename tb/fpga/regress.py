"""pytest entry: builds the iCEBreaker top on Icarus and runs its BIST tests."""
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).parent
ROOT = HERE.parents[1]
SOURCES = [ROOT / "rtl" / f for f in ("ecc_pkg.sv", "ecc_enc.sv", "ecc_dec.sv", "ecc_mem_ctrl.sv")] + [ROOT / "fpga" / "top.sv"]


def test_top():
    runner = get_runner("icarus")
    runner.build(sources=SOURCES, hdl_toplevel="top", build_dir=HERE / "sim_build", timescale=("1ns", "1ps"))
    runner.test(test_module=["test_top"], hdl_toplevel="top", test_dir=HERE, results_xml=HERE / "results.xml")
