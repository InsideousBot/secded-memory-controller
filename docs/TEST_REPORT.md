# Test report — ecc_mem_ctrl

| | |
|---|---|
| Design under test | `rtl/ecc_pkg.sv`, `rtl/ecc_enc.sv`, `rtl/ecc_dec.sv`, `rtl/ecc_mem_ctrl.sv` (DATA_W=32, ADDR_W=4) |
| Commit | dc190e5 (plus the watchdog fix in this report's commit) |
| Date | 2026-11-20 |
| Host | macOS, Apple Silicon |
| Tools | Icarus Verilog 13.0, Verilator 5.054, Yosys 0.71, cocotb 2.1.0, pyuvm 5.0.0, LibreLane 3.0.17 (sky130A), Python 3.12 |
| Verdict | **PASS** — every method below passed; no design change was needed during this campaign |

Every result in this report was produced in one sitting on the commit above, from the commands shown.
Earlier development runs are not counted.

## 1. Regression (`.venv/bin/pytest -q`)

20 tests, 160 s: ECC core directed + pyuvm random (10 seeds), Tiny Tapeout pin test, FPGA self-test,
SystemVerilog bench on Verilator and Icarus, formal code and controller proofs, gate-level on the
Yosys netlist and the sky130 post-layout netlist, ion-strike replay, mutation smoke run. **20 passed.**

## 2. Formal proofs (`make -C tb/formal all`)

| Proof | Engine | Result |
|---|---|---|
| SECDED code, all 2³² data × all 2³⁹ error masks: 0 flips clean, 1 corrected, 2 detected, odd never clean, flags exclusive | Yosys `sat -prove-asserts` | **SUCCESS** |
| Controller protocol: ack/flag/fault rules, no ack without request, ack within 3 cycles | Yosys `sat -tempinduct`, induction length 5 | **SUCCESS** |
| Vacuity guard: ack reachable under the same assumptions | `sat -prove ack 0`, a trace must exist | **trace found** (proofs are not vacuous) |

## 3. SystemVerilog lab bench, long soaks (`make -C tb/sv …`)

Exhaustive 39 single-bit and 741 double-bit injections, triple-bit sampling, protocol corner cases,
then a random soak; every transaction checked against the tabulated reference code, including the
stored 39-bit word and the hold of `rdata` between reads.

| Simulator | Seed | Soak ops | Checks | Errors |
|---|---|---|---|---|
| Verilator 5.054 | 1 | 200,000 | 5,317,980 | 0 |
| Verilator 5.054 | 2 | 200,000 | 5,316,939 | 0 |
| Verilator 5.054 | 3 | 200,000 | 5,315,961 | 0 |
| Verilator 5.054 | 4 | 200,000 | 5,316,181 | 0 |
| Verilator 5.054 | 5 | 200,000 | 5,320,153 | 0 |
| Icarus 13.0 | 1 | 30,000 | 900,935 | 0 |
| Icarus 13.0 | 2 | 30,000 | 900,435 | 0 |
| Icarus 13.0 | 3 | 30,000 | 899,268 | 0 |

Functional coverage every run: singles 39/39, doubles 741/741, addresses 16/16, FSM states 3/3.
Over 29 million checks, zero mismatches.

## 4. Code coverage (`make -C tb/sv cov`, Verilator line + toggle)

| File | Points | Covered |
|---|---|---|
| ecc_enc.sv | 7 | 7 (100 %) |
| ecc_dec.sv | 10 | 10 (100 %) |
| ecc_mem_ctrl.sv | 38 | 38 (100 %) |

## 5. Gate-level simulation (`make -C tb/gls … SOAK=20000`)

| Netlist | Injection | Checks | Errors |
|---|---|---|---|
| Yosys `synth` gates, INJECT=1 | full (39 singles, 741 doubles, triples, soak) | 616,542 | 0 |
| sky130 post-layout `final/nl`, PDK functional cell models | clean traffic + protocol + soak | 508,299 | 0 |

## 6. Ions on the real placement (`tb/rad/strike.py --strikes 2000000 --seed 7`)

Independent seed from the development run (seed 7 vs 1), four times the strikes. Same conclusions:

| Radius | P(hit) | P(≥2 bits of one word \| hit), as placed | same, 2-D interleaved | uncorrectable/day, quiet LEO, as placed |
|---|---|---|---|---|
| 0.25 µm | 0.216 | 1.1e-4 | 0 | 6.8e-9 |
| 0.5 µm | 0.254 | 1.9e-4 | 0 | 1.1e-8 |
| 1 µm | 0.333 | 3.5e-4 | 0 | 1.9e-8 |
| 2 µm | 0.476 | 2.2e-3 | 0 | 1.0e-7 |

Largest cluster seen: 4 bits (11 of 666,000 hits at 1 µm). Accumulation between 60 s scrubs:
1.7e-13/day quiet, 1.7e-7/day in a ×1000 solar event, so scrub every ≤ 6 s during an event.

Replay of 2,000 geometry-derived strikes on the RTL (in the regression): every affected word
classified exactly as the reference code predicts; 0 silent miscorrections.

## 7. Mutation score and diagnostic coverage (`tb/mutate/run_mutants.py --rtl 150 --gate 300 --seed 2`)

Fresh seed (2) and a larger set than the development run. Full tables with every survivor's source
line: `tb/mutate/report_campaign.md`.

| Level | Applied | Killed | Survived | Score / coverage |
|---|---|---|---|---|
| RTL mutants (bench qualification) | 147 (3 not applied by Yosys, excluded) | 132 | 15 | **89.8 %** killed |
| Gate-level stuck-at faults | 300 | 297 | 3 | **99.0 %** killed |

| Stuck-at outcome at the ports | Count |
|---|---|
| detected (flag, ack or fault differs) | 290 |
| dangerous undetected (wrong data, expected flags) | 7 |
| masked | 3 |
| **diagnostic coverage** = detected / (detected + dangerous) | **97.6 %** |

All 7 dangerous undetected faults are on `wdata`, `enc_in`, `cor` or `rdata`: the data path before
the encoder and after the decoder, outside what memory ECC can protect. None is inside the memory,
check bits, syndrome or correction logic. Of the 15 RTL survivors, 10 are the known equivalent
classes (constant-zero bits of the position table, the decoder's unused internal `ovr`, a correction
term that only matters when `rdata` is undefined by spec); 5 are unreviewed and listed in the report.

## What this does and does not establish

Established: the code is correct for all inputs (proof), the controller obeys its protocol for all
input sequences (proof), the RTL does what the independent model says over tens of millions of checked
transactions on two simulators, every RTL statement and toggle was exercised, synthesis and layout
preserved the behaviour (gate-level), the bench itself catches planted bugs (mutation score), stuck
gates are visible to the host except on the unprotected bus edges (diagnostic coverage), and the
physical placement's exposure to single-ion double-bit errors is quantified with a design fix shown
to remove it.

Not established: behaviour with real timing (no SDF simulation), real silicon, measured
cross-sections for this die, and anything about the Tiny Tapeout wrapper or FPGA top beyond their own
RTL tests.

Two bench defects were found and fixed during this campaign, neither in the design: the watchdog
budget did not scale with soak length (Verilator 200,000-op runs tripped it), and before that the
mutation campaign exposed a missing check for `rdata` holding between reads.
