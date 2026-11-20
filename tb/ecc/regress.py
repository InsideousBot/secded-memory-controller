"""pytest entry: builds once per seed and runs every cocotb test module on Icarus."""
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

HERE = Path(__file__).parent
RTL = HERE.parents[1] / "rtl"
SOURCES = [RTL / f for f in ("ecc_pkg.sv", "ecc_enc.sv", "ecc_dec.sv", "ecc_mem_ctrl.sv")]


@pytest.mark.parametrize("seed", range(10))
def test_ecc(seed):
    runner = get_runner("icarus")
    runner.build(sources=SOURCES, hdl_toplevel="ecc_mem_ctrl", build_dir=HERE / "sim_build", timescale=("1ns", "1ps"))
    runner.test(test_module=["test_mem_ctrl", "test_uvm"], hdl_toplevel="ecc_mem_ctrl",
                seed=seed, test_dir=HERE, results_xml=HERE / f"results_{seed}.xml")
