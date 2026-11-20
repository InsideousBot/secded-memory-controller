"""Drives tt_um_ecc_mem_ctrl through the Tiny Tapeout pins only; tb/ecc/ecc_model.py predicts results."""
import random
import sys
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

sys.path.insert(0, str(Path(__file__).parents[1] / "ecc"))
from ecc_model import WORD_W, decode, encode  # noqa: E402

WRITE, READ, NEXT, CLR, INJ = 1, 2, 3, 4, 5
DEPTH = 16


async def byte(dut, b):
    """One byte on ui_in with a rising edge on STB (uio[0])."""
    await FallingEdge(dut.clk)
    dut.ui_in.value, dut.uio_in.value = b, 1
    await FallingEdge(dut.clk)
    dut.uio_in.value = 0


def status(dut):
    """-> (busy, err_single, err_double, fault) from uio[4:1]."""
    s = int(dut.uio_out.value)
    return tuple(s >> i & 1 for i in (1, 2, 3, 4))


async def wait_idle(dut):
    while status(dut)[0]:
        await FallingEdge(dut.clk)


async def write(dut, addr, data):
    await byte(dut, addr << 4 | WRITE)
    for i in range(4):
        await byte(dut, data >> 8 * i & 0xFF)
    await wait_idle(dut)


async def read(dut, addr):
    """-> (data, err_single, err_double) like ecc_model.decode."""
    await byte(dut, addr << 4 | READ)
    await wait_idle(dut)
    data = 0
    for i in range(4):
        data |= int(dut.uo_out.value) << 8 * i
        await byte(dut, NEXT)
    return (data,) + status(dut)[1:3]


async def inject(dut, mask):
    await byte(dut, INJ)
    for i in range(5):
        await byte(dut, mask >> 8 * i & 0xFF)


@cocotb.test()
async def tt_pins(dut):
    cocotb.start_soon(Clock(dut.clk, 20, unit="ns").start())
    dut.ena.value, dut.ui_in.value, dut.uio_in.value, dut.rst_n.value = 1, 0, 0, 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    vals = [random.Random(a).getrandbits(32) for a in range(DEPTH)]
    for a, v in enumerate(vals):
        await write(dut, a, v)
    for a, v in enumerate(vals):
        assert await read(dut, a) == (v, 0, 0), f"addr {a}"

    for bit in range(WORD_W):  # every single-bit position: corrected, then scrubbed
        a = bit % DEPTH
        await inject(dut, 1 << bit)
        await write(dut, a, vals[a])
        assert await read(dut, a) == decode(encode(vals[a]) ^ 1 << bit) == (vals[a], 1, 0), f"bit {bit}"
        assert await read(dut, a) == (vals[a], 0, 0), f"writeback bit {bit}"
    assert status(dut)[3] == 0

    await inject(dut, 1 << 3 | 1 << 20)  # double-bit: flagged, sticky fault, cleared by CLR
    await write(dut, 5, vals[5])
    assert (await read(dut, 5))[1:] == decode(encode(vals[5]) ^ (1 << 3 | 1 << 20))[1:] == (0, 1)
    assert status(dut)[3] == 1
    await write(dut, 6, vals[6])  # the mask was one-shot: next write is clean
    assert await read(dut, 6) == (vals[6], 0, 0) and status(dut)[3] == 1
    await byte(dut, CLR)
    await FallingEdge(dut.clk)  # fault_clr pulses the cycle after the CLR byte
    assert status(dut)[3] == 0
    await write(dut, 5, vals[5])
    assert await read(dut, 5) == (vals[5], 0, 0)
