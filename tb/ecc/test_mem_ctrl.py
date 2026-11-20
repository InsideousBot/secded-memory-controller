import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

DEPTH, WORD_W = 16, 39  # ADDR_W=4, 32 data + 6 check + 1 overall parity


async def op(dut, we, addr, data=0):
    """Hold req until ack; return (rdata, err_single, err_double) sampled with ack."""
    await FallingEdge(dut.clk)
    dut.req.value, dut.we.value, dut.addr.value, dut.wdata.value = 1, we, addr, data
    await FallingEdge(dut.clk)
    while not dut.ack.value:
        await FallingEdge(dut.clk)
    dut.req.value = 0
    rd = None if we else int(dut.rdata.value)  # rdata is X until the first read
    return rd, int(dut.err_single.value), int(dut.err_double.value)


def flip(dut, addr, *bits):
    v = int(dut.mem[addr].value)
    for b in bits:
        v ^= 1 << b
    dut.mem[addr].value = v


@cocotb.test()
async def secded(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.req.value = dut.fault_clr.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    vals = [random.Random(a).getrandbits(32) for a in range(DEPTH)]
    for a, v in enumerate(vals):
        await op(dut, 1, a, v)
    for a, v in enumerate(vals):
        assert await op(dut, 0, a) == (v, 0, 0)

    for bit in range(WORD_W):  # every single-bit flip is corrected and scrubbed
        a = bit % DEPTH
        flip(dut, a, bit)
        assert await op(dut, 0, a) == (vals[a], 1, 0), f"bit {bit}"
        assert await op(dut, 0, a) == (vals[a], 0, 0), f"writeback bit {bit}"
    assert dut.fault.value == 0

    flip(dut, 5, 3, 20)  # double-bit: detected, not corrected, sticky fault
    _, s, d = await op(dut, 0, 5)
    assert (s, d) == (0, 1) and dut.fault.value == 1
    await FallingEdge(dut.clk)
    dut.fault_clr.value = 1
    await FallingEdge(dut.clk)
    dut.fault_clr.value = 0
    assert dut.fault.value == 0
    await op(dut, 1, 5, vals[5])
    assert await op(dut, 0, 5) == (vals[5], 0, 0)
