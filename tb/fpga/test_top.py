import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

DONE = 6  # state_t encoding in fpga/top.sv


async def reset(dut):
    cocotb.start_soon(Clock(dut.CLK, 83, unit="ns").start())  # ~12 MHz
    dut.BTN_N.value = 0
    await ClockCycles(dut.CLK, 3)
    await FallingEdge(dut.CLK)
    dut.BTN_N.value = 1


async def wait_done(dut):
    for _ in range(300):  # BIST is ~90 cycles
        await FallingEdge(dut.CLK)
        if int(dut.state.value) == DONE:
            return
    raise AssertionError("BIST did not finish")


@cocotb.test()
async def bist_passes(dut):
    await reset(dut)
    await ClockCycles(dut.CLK, 10)
    assert dut.LED1.value == 1, "LED1 solid while busy"
    await wait_done(dut)
    assert (dut.LEDG_N.value, dut.LEDR_N.value, dut.LED1.value) == (0, 0, 0)  # pass lit, fault lit (sticky from the double), heartbeat low


@cocotb.test()
async def bist_catches_corruption(dut):
    """A single-bit upset during the clean read sweep must clear the pass LED."""
    await reset(dut)
    while int(dut.state.value) != 1:  # RD
        await FallingEdge(dut.CLK)
    dut.u_ctrl.mem[9].value = int(dut.u_ctrl.mem[9].value) ^ (1 << 30)
    await wait_done(dut)
    assert dut.LEDG_N.value == 1
