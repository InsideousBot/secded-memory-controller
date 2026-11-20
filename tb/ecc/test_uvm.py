"""pyuvm testbench: random sequence -> driver (with backdoor fault injection) -> DUT,
monitor -> scoreboard with a bit-exact reference model and bin coverage."""
import random

import cocotb
import pyuvm
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge
from pyuvm import (uvm_analysis_port, uvm_driver, uvm_env, uvm_monitor, uvm_scoreboard,
                   uvm_sequence, uvm_sequence_item, uvm_sequencer, uvm_test,
                   uvm_tlm_analysis_fifo)

import ecc_model as m

DEPTH = 16
BINS = {"clean", "double"} | {f"single_{b}" for b in range(m.WORD_W)}


class EccItem(uvm_sequence_item):
    def __init__(self, name, we=0, addr=0, data=0, flips=(), fault_clr=0):
        super().__init__(name)
        self.we, self.addr, self.data, self.flips, self.fault_clr = we, addr, data, flips, fault_clr

    def __str__(self):
        return f"{'W' if self.we else 'R'} a={self.addr} d={self.data:#x} flips={self.flips} clr={self.fault_clr}"


class EccSeq(uvm_sequence):
    def __init__(self, name, n=1000):
        super().__init__(name)
        self.n = n

    async def do(self, **kw):
        item = EccItem("item", **kw)
        await self.start_item(item)
        await self.finish_item(item)

    async def body(self):
        for a in range(DEPTH):  # init every word so reads never see X
            await self.do(we=1, addr=a, data=random.getrandbits(m.DATA_W))
        for b in range(m.WORD_W):  # directed: every single-bit position once
            await self.do(addr=b % DEPTH, flips=(b,))
        for _ in range(self.n):
            r, addr, clr = random.random(), random.randrange(DEPTH), random.random() < 0.1
            if r < 0.3:
                await self.do(we=1, addr=addr, data=random.getrandbits(m.DATA_W), fault_clr=clr)
            elif r < 0.6:
                await self.do(addr=addr, fault_clr=clr)
            elif r < 0.9:
                await self.do(addr=addr, flips=(random.randrange(m.WORD_W),), fault_clr=clr)
            else:
                await self.do(addr=addr, flips=tuple(random.sample(range(m.WORD_W), 2)), fault_clr=clr)


class Driver(uvm_driver):
    def build_phase(self):
        self.ap = uvm_analysis_port("ap", self)

    async def run_phase(self):
        dut = cocotb.top
        while True:
            item = await self.seq_item_port.get_next_item()
            await FallingEdge(dut.clk)
            if item.fault_clr:
                dut.fault_clr.value = 1
                await FallingEdge(dut.clk)
                dut.fault_clr.value = 0
            if item.flips:  # fault injection: flip stored bits behind the DUT's back
                v = int(dut.mem[item.addr].value)
                for b in item.flips:
                    v ^= 1 << b
                dut.mem[item.addr].value = v
            dut.req.value, dut.we.value, dut.addr.value, dut.wdata.value = 1, item.we, item.addr, item.data
            self.ap.write(item)
            await FallingEdge(dut.clk)
            while not dut.ack.value:
                await FallingEdge(dut.clk)
            dut.req.value = 0
            self.seq_item_port.item_done()


class Monitor(uvm_monitor):
    def build_phase(self):
        self.ap = uvm_analysis_port("ap", self)

    async def run_phase(self):
        dut = cocotb.top
        while True:
            await FallingEdge(dut.clk)
            if dut.ack.value:
                we = int(dut.we.value)
                self.ap.write((we, int(dut.addr.value), None if we else int(dut.rdata.value),
                               int(dut.err_single.value), int(dut.err_double.value), int(dut.fault.value)))


class Scoreboard(uvm_scoreboard):
    def build_phase(self):
        self.cmd_fifo = uvm_tlm_analysis_fifo("cmd_fifo", self)
        self.rsp_fifo = uvm_tlm_analysis_fifo("rsp_fifo", self)
        self.mem, self.fault, self.bins, self.errors, self.count = {}, 0, set(), 0, 0

    def predict(self, item):
        if item.fault_clr:
            self.fault = 0
        if item.we:
            self.mem[item.addr] = m.encode(item.data)
            return None, 0, 0, self.fault
        word = self.mem[item.addr]
        for b in item.flips:
            word ^= 1 << b
        data, single, double = m.decode(word)
        self.mem[item.addr] = m.encode(data) if single else word  # writeback only on single
        self.fault |= double
        self.bins.add("double" if double else f"single_{item.flips[0]}" if single and len(item.flips) == 1
                      else "single_alias" if single else "clean")
        return None if double else data, single, double, self.fault

    def check_phase(self):
        while True:
            got, item = self.cmd_fifo.try_get()
            if not got:
                break
            got, rsp = self.rsp_fifo.try_get()
            assert got, "response missing"
            we, addr, rdata, s, d, fault = rsp
            exp = self.predict(item)
            act = (None if d else rdata, s, d, fault)
            self.count += 1
            if (we, addr) != (item.we, item.addr) or act != exp:
                self.errors += 1
                self.logger.error(f"{item}: expected {exp} got {act}")
        assert not self.rsp_fifo.try_get()[0], "unexpected extra response"
        self.logger.info(f"{self.count} transactions checked, bins hit: {len(self.bins)}")
        assert self.errors == 0, f"{self.errors} mismatches"
        assert BINS <= self.bins, f"coverage holes: {sorted(BINS - self.bins)}"


class EccEnv(uvm_env):
    def build_phase(self):
        self.seqr = uvm_sequencer("seqr", self)
        self.drv = Driver("drv", self)
        self.mon = Monitor("mon", self)
        self.sb = Scoreboard("sb", self)

    def connect_phase(self):
        self.drv.seq_item_port.connect(self.seqr.seq_item_export)
        self.drv.ap.connect(self.sb.cmd_fifo.analysis_export)
        self.mon.ap.connect(self.sb.rsp_fifo.analysis_export)


@pyuvm.test()
class EccTest(uvm_test):
    def build_phase(self):
        self.env = EccEnv("env", self)

    async def run_phase(self):
        self.raise_objection()
        dut = cocotb.top
        cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
        dut.req.value = dut.fault_clr.value = 0
        dut.rst_n.value = 0
        await ClockCycles(dut.clk, 2)
        await FallingEdge(dut.clk)
        dut.rst_n.value = 1
        await EccSeq("seq").start(self.env.seqr)
        self.drop_objection()
