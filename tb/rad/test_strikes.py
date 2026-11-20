"""Replay geometry-derived ion strikes (tb/rad/strikes.json, from strike.py) on the RTL.

Each strike is the set of memory bits an ion flips given the real placement; a strike may touch
several words and several bits per word. The DUT must classify each affected word exactly as the
reference code predicts, and the tally reports what the layout turns ions into."""
import json
import sys
from collections import Counter
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ecc"))
import ecc_model as m  # noqa: E402

STRIKES = json.loads((Path(__file__).parent / "strikes.json").read_text())


async def op(dut, we, addr, data=0):
    await FallingEdge(dut.clk)
    dut.req.value, dut.we.value, dut.addr.value, dut.wdata.value = 1, we, addr, data
    await FallingEdge(dut.clk)
    while not dut.ack.value:
        await FallingEdge(dut.clk)
    dut.req.value = 0
    return (None if we else int(dut.rdata.value)), int(dut.err_single.value), int(dut.err_double.value)


@cocotb.test()
async def replay_strikes(dut):
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.req.value = dut.fault_clr.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 2)
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1

    data = [0x5A5A0000 | a for a in range(16)]
    for a, d in enumerate(data):
        await op(dut, 1, a, d)

    tally = Counter()
    for strike in STRIKES:
        await ClockCycles(dut.clk, 2)               # let a pending writeback land before the next ion
        for a_s, mask in strike.items():           # flip every bit the ion reached, all words at once
            a = int(a_s)
            dut.mem[a].value = int(dut.mem[a].value) ^ mask
        for a_s, mask in strike.items():
            a = int(a_s)
            exp_data, exp_s, exp_d = m.decode(m.encode(data[a]) ^ mask)
            rd, s, d = await op(dut, 0, a)
            assert (s, d) == (exp_s, exp_d), f"strike {strike}: word {a} flags {s},{d} expected {exp_s},{exp_d}"
            if not d:
                assert rd == exp_data, f"strike {strike}: word {a} data {rd:#x} expected {exp_data:#x}"
            n = bin(mask).count("1")
            tally["corrected" if (n == 1) else "detected (uncorrectable)" if d else "silent miscorrection" if rd != data[a] else "multi-bit, lucky"] += 1
            if d:
                await FallingEdge(dut.clk); dut.fault_clr.value = 1
                await FallingEdge(dut.clk); dut.fault_clr.value = 0
            if n != 1:                              # restore anything SECDED could not: flight software's job
                await op(dut, 1, a, data[a])
    dut._log.info(f"{len(STRIKES)} strikes, {sum(tally.values())} affected words: {dict(tally)}")
    assert tally["silent miscorrection"] == 0 or tally["silent miscorrection"] < 0.01 * sum(tally.values())
