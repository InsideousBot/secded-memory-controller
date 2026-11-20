"""pytest entry: builds the Tiny Tapeout wrapper and drives it through the pins on Icarus."""
from pathlib import Path

from cocotb_tools.runner import get_runner

HERE = Path(__file__).parent
RTL = HERE.parents[1] / "rtl"
SOURCES = [RTL / f for f in ("ecc_pkg.sv", "ecc_enc.sv", "ecc_dec.sv", "ecc_mem_ctrl.sv", "tt_um_ecc_mem_ctrl.sv")]


def test_tt():
    runner = get_runner("icarus")
    runner.build(sources=SOURCES, hdl_toplevel="tt_um_ecc_mem_ctrl", build_dir=HERE / "sim_build", timescale=("1ns", "1ps"))
    runner.test(test_module=["test_tt"], hdl_toplevel="tt_um_ecc_mem_ctrl", test_dir=HERE, results_xml=HERE / "results.xml")
