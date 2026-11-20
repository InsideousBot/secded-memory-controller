# ECC Memory Controller — Roadmap to Silicon

Goal: a fabricated 32-bit SECDED ECC memory controller on a Tiny Tapeout shuttle,
with a UVM-style Python testbench, fault-injection regression, synthesis/PPA report,
and (optional) FPGA bring-up. Everything below runs on this Mac with open-source tools.

Target: submit to the next Tiny Tapeout shuttle (TTIHP27a / TTGF27a close ~Jan 2027;
check https://tinytapeout.com/runs for the exact date). That is ~8 weeks from today
(2026-11-20). The design is small, so this is realistic if phases 1-3 are done by week 5.

## Status (2026-11-20)

| Phase | State | Where |
|---|---|---|
| 0 Toolchain | done | this file, `tb/smoke` |
| 1 Spec + RTL | done | `rtl/`, `docs/SPEC.md`, `tb/ecc/test_mem_ctrl.py` |
| 2 Verification | done | `tb/ecc/test_uvm.py`, `tb/ecc/regress.py`, CI |
| 3 Synthesis + PPA | done | `asic/`, `docs/PPA.md` |
| 4 Tiny Tapeout | wrapper + pin tests done, **not submitted** (owner chose not to fabricate) | `rtl/tt_um_ecc_mem_ctrl.sv`, `tb/tt/`, `tt/`, `docs/TT.md` |
| 5 FPGA | built and simulated, **no board** | `fpga/`, `tb/fpga/`, `docs/FPGA.md` |
| 6 Bring-up | not applicable without silicon | |
| Visualization | layout, schematics, interactive decoder | `viz/` |
| Verification campaign | SV lab bench (2 simulators, 100 % line+toggle), formal proofs, gate-level sim, mutation score, stuck-at diagnostic coverage, ion strikes on the real placement | `tb/sv`, `tb/formal`, `tb/gls`, `tb/mutate`, `tb/rad`, `docs/VERIFICATION.md`, `docs/RADIATION.md` |

Run everything: `.venv/bin/pytest -q` (ECC core x10 seeds, Tiny Tapeout pins, FPGA self-test, SV bench on
Verilator + Icarus, formal proofs, gate-level sims). `make -C tb/sv cov` prints RTL coverage.

## Fixed design decisions (made now so nothing is re-argued later)

| Item | Decision | Why |
|---|---|---|
| Code | Hamming(39,32) SECDED: 6 Hamming bits + 1 overall parity | Standard, cheapest SECDED for 32 bits |
| Params | `DATA_W=32`, `ADDR_W` (depth) | Resume says parameterized; check bits derived from `DATA_W` |
| Core port | Parallel req/we/addr/wdata -> ack/rdata/err_single/err_double | Simplest to verify and synthesize |
| Memory | Behavioural 39-bit-wide array, same RTL for sim/FPGA/ASIC | Flops on ASIC, inferred BRAM on FPGA |
| Recovery | On single-bit error: correct, write back, flag. On double-bit: flag + hold `fault` until reset-of-fault | This is the "recovery FSM" on the resume. No background scrubber. |
| Chip pins | Tiny Tapeout gives 8 in / 8 out / 8 bidir + clk/rst. Core is wrapped in a small SPI-style serial shell for the chip only | 32-bit parallel does not fit 24 pins |
| Chip memory | Small depth on silicon (target 16 x 39 bits); depth is a parameter so sim/FPGA can go deeper | Each TT tile is ~1000 gates at ~$50; flops are the area cost |
| Sim | Icarus Verilog first (zero setup friction), Verilator if speed matters | Both free, both run cocotb |
| Testbench | cocotb + pyuvm in a Python 3.12 venv | Real UVM architecture without a commercial simulator. Py3.14 support in cocotb/pyuvm is not confirmed, so 3.12. |
| Synthesis/PPA | Yosys for quick gate counts; OpenLane 2 in Docker (Sky130 or IHP PDK, whichever the shuttle uses) for area, power, STA | Same flow Tiny Tapeout runs on submit, so numbers are the real ones |
| Fab | Tiny Tapeout | Only route to real silicon at student prices |

Cut on purpose (say so if you want any back): AXI/Wishbone bus wrapper, background scrubbing,
multi-bank arbitration, SV UVM on a commercial simulator, Cadence tools (no license here).

## Phases

### Phase 0 — Toolchain (half a day)
- `brew install icarus-verilog yosys verilator`
- Python 3.12 venv; `pip install cocotb pyuvm pytest`
- Docker already present; pull OpenLane 2 image when phase 4 starts.
- `git init`, this file is the first commit.
- Exit: a 5-line Verilog counter simulates under cocotb.

### Phase 1 — Spec + RTL (week 1-2)
Files: `rtl/ecc_enc.sv`, `rtl/ecc_dec.sv`, `rtl/mem_ctrl.sv` (FSM + memory), `rtl/ecc_top.sv`.
- `docs/SPEC.md`: port list, timing diagram for one read and one write, FSM state table, check-bit matrix.
- Encoder/decoder are pure combinational. Controller is one FSM: IDLE -> READ -> CHECK -> WRITEBACK | FAULT -> IDLE.
- Each module gets one tiny self-check test as it lands.
- Exit: write then read of every address round-trips; a forced 1-bit flip is corrected; a 2-bit flip raises `err_double`.

### Phase 2 — UVM-style verification (week 2-4)
Files: `tb/` — pyuvm env with driver, monitor, scoreboard (Python reference model of SECDED), coverage of
{no error, each of 39 single-bit positions, double-bit, back-to-back ops}.
- Fault injection: backdoor-poke bits in the memory array between transactions.
- `pytest` regression: random seeds, runs in CI (GitHub Actions, free).
- Exit: 100% of the coverage list hit, 0 failures over 1000 random transactions x 10 seeds.

### Phase 3 — Synthesis + PPA (week 4-5)
- Yosys `synth` + `stat`: gate count per module, confirm it fits the tile budget. If memory is too big, cut depth, not features.
- OpenLane 2 run with the target PDK: area, critical path (OpenSTA), power estimate.
- `docs/PPA.md`: numbers, what the critical path is (expect: syndrome -> correct -> writeback mux), one tradeoff tried (e.g. registered vs. unregistered decoder).
- Exit: timing met at the shuttle clock (TT runs tens of MHz; the design should do far better), area within the tiles you will pay for.

### Phase 4 — Tiny Tapeout submission (week 5-7)
- Fork the TT template repo, drop RTL in, write the serial pin wrapper (`rtl/tt_wrapper.sv`), `info.yaml`, `docs/info.md`.
- TT's GitHub Action runs the real OpenLane flow and gives you the GDS. Fix anything it flags.
- Reserve tiles and pay (expect a few tiles at ~$50 each, min $100; confirm on their calculator).
- Exit: green GDS action, design submitted before the shuttle deadline. Chips arrive months later with a breakout board.

### Phase 5 — FPGA prototype (optional, parallel with phase 4)
- Only if you have a board. Open flow: iCEBreaker (iCE40) via yosys + nextpnr. Penn lab board (Xilinx) via Vivado also fine.
- Reuse the serial wrapper so the same host script drives FPGA and later the real chip.
- Exit: host script writes/reads memory and sees a corrected error on the board.

### Phase 6 — Silicon bring-up (when chips arrive, ~Q4 2027)
- Same host script as phase 5 against the TT demo board. Inject errors via the test-mode input pin, confirm correction/flags.

## Order of work in this repo
1. Phase 0 install  2. SPEC.md  3. encoder+decoder+tests  4. FSM+memory+tests  5. pyuvm env
6. Yosys gate count (early, to size the memory)  7. OpenLane PPA  8. TT wrapper + submit  9. FPGA if board

## Resume truth table
| Bullet | Covered by |
|---|---|
| Parameterized 32-bit ECC controller | Phase 1 |
| SECDED RTL, recovery FSM, SBE correct / DBE detect | Phase 1 |
| UVM, Python, fault injection, regression | Phase 2 |
| FPGA prototyping | Phase 5 (only true if you do it) |
| ASIC synthesis, timing, PPA | Phase 3 |
| Cadence EDA tools | Not covered. Change to "OpenLane/Yosys/OpenSTA" unless you run Genus on a Penn server |
