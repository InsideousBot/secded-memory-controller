# Verification campaign — ecc_mem_ctrl

Goal: make "fully tested" measurable. Four layers, each catching what the others cannot:

| Layer | Catches | Where |
|---|---|---|
| Formal proof (Yosys SAT, k-induction) | bugs in the code or protocol for **all** inputs, not samples | `tb/formal` |
| SystemVerilog lab bench, two simulators | behaviour bugs, protocol corner cases, simulator-specific misreads | `tb/sv` |
| Code coverage (line + toggle, Verilator) | RTL the stimulus never reached | `make -C tb/sv cov` |
| Gate-level simulation (Yosys netlist, sky130 post-layout netlist) | synthesis or layout changing behaviour | `tb/gls` |

Plus the earlier layers: directed cocotb self-check and pyuvm constrained-random regression against a
Python model (`tb/ecc`), Tiny Tapeout pin-level test (`tb/tt`), FPGA self-test (`tb/fpga`).
Everything runs from one command: `.venv/bin/pytest -q`.

## Method, and where it comes from

Industry practice for memory ECC blocks splits into formal reasoning about the code equations and
simulation with reactive error injection through the normal write path, with coverage bins derived from
the RTL (DVCon, "A Generic Configurable Error Injection Agent for On-Chip Memories"; Design&Reuse,
"Efficient methodology for design and verification of Memory ECC error management logic in safety
critical SoCs"). Silicon vendors place the injection point after the encoder and before the RAM
(Microchip reference manuals, "ECC Error Injection for Testing"), which is exactly what the `INJECT`
hook in `ecc_mem_ctrl` does. This campaign follows that split: prove the equations, inject through the
write path, close coverage, then repeat on gates.

## 1. Formal proofs (`tb/formal`)

**Code proof** (`ecc_code_formal.sv`, combinational, `sat -prove-asserts`). For every 32-bit data word and
every 39-bit error mask simultaneously (one SAT problem: 17,759 variables, 49,043 clauses):

| Property | Result |
|---|---|
| 0 flips: data passes untouched, no flags | proven |
| exactly 1 flip, any of 39 positions: corrected, `single`, not `double` | proven |
| exactly 2 flips, any of 741 pairs: `double`, not `single` | proven |
| any odd number of flips: never reads as clean | proven |
| `single` and `double` never both | proven |

**Controller proof** (`ctrl_formal.sv`, `sat -tempinduct`, induction length 5). Environment: reset in
cycle 0 only, `req` held until `ack`. Proven for all reachable states and all input sequences:

| Property | Result |
|---|---|
| consecutive acks only for back-to-back writes | proven |
| `err_single` / `err_double` only in an ack cycle, never both | proven |
| `err_double` sets `fault` in the same cycle | proven |
| `fault` clears only through `fault_clr` | proven |
| no ack without a request in the previous two cycles | proven |
| ack within 3 cycles of a held request | proven |

**Vacuity guard** (`make -C tb/formal sanity`): under the same assumptions the solver must be able to
reach `ack = 1`. It does (a trace is found), so the proofs are not passing on an empty environment.
This guard caught a real mistake during development: with reset modelled as an initialised local
instead of an input the first version proved a false property.

## 2. SystemVerilog lab bench (`tb/sv/tb_ecc.sv`)

Self-checking, white-box, deterministic seed, one file. Reference model `ecc_ref_pkg.sv` is the
Hamming(39,32) code as a **table** (six H-matrix row masks and 32 bit positions, generated from a
one-line Python expression), independent of the RTL's constant functions.

Phases, in order:

| Phase | What | Scale |
|---|---|---|
| reset | all outputs quiet after reset | |
| patterns | all-0, all-1, 0xAA.., 0x55.., walking ones, per address, write then read | 7 x 16 words |
| single-bit | every stored bit position injected on write; read corrects; second read confirms scrub | 39 positions x 4 words |
| double-bit | every pair of positions injected; read flags `err_double` and sticky `fault`; cleared | **741 pairs x 2 words** |
| triple-bit | 300 random 3-flip masks: never read as clean (odd parity); records how many are silently miscorrected | 300 |
| protocol | early `req` drop, `fault_clr` coincident with a double-error ack (set wins, clear wins next cycle), reset mid-read (no ack, memory kept), `req` held across 5 writes (exactly 5 acks), 64 back-to-back ops, writes while `fault` is set | |
| soak | random writes / reads / injections / clears against the scoreboard | 20,000 ops |

Checks on every transaction: flags, `rdata`, `fault`, and the **stored 39-bit word itself** against the
reference memory (so scrub-on-read and the inject XOR are checked bit for bit, not inferred).
A running protocol checker samples every cycle (ack rules, flag rules, fault rules).

| Simulator | Soak | Checks | Errors | Functional coverage |
|---|---|---|---|---|
| Verilator 5.054 | 20,000 | 630,733 | 0 | singles 39/39, doubles 741/741, addresses 16/16, FSM states 3/3 |
| Icarus 13 | 5,000 | 246,873 | 0 | same |

Triple-bit finding: 0 of 300 flagged as double, 299 to 300 silently miscorrected, 0 read as clean. That
is the SECDED limit, now measured, and it is the argument for scrubbing on every single-bit hit so that
a second upset never meets a first one.

## 3. Code coverage (Verilator, `make -C tb/sv cov`)

Line and toggle points instrumented by Verilator in the RTL, after the Verilator run above:

| File | Points | Covered |
|---|---|---|
| ecc_enc.sv | 7 | 7 (100 %) |
| ecc_dec.sv | 10 | 10 (100 %) |
| ecc_mem_ctrl.sv | 38 | 38 (100 %) |

`ecc_pkg.sv` has only constant functions, so it has no runtime points. The bench itself is excluded.

## 4. Gate-level simulation (`tb/gls`)

The same bench, with the white-box checks compiled out (`-DGLS`), against gates:

| Netlist | Cells | Error injection | Checks | Result |
|---|---|---|---|---|
| Yosys `synth` generic gates, `INJECT=1` | 1,694 + hook | full: 39 singles, 741 doubles, triples, soak 3,000 | 188,103 | PASS |
| sky130 post-layout `final/nl/ecc_mem_ctrl.nl.v` from the signoff run, PDK functional cell models, unit delays | 4,280 | none (netlist predates the hook); patterns, protocol, soak 3,000 | 81,206 | PASS |

The first proves synthesis did not change behaviour, including correction. The second proves the
physical netlist that went through place, route, DRC and LVS still runs the protocol correctly with
the foundry's own cell models.

## What "100 %" means here, and what it does not

Covered: every statement and signal toggle in the RTL, every single- and double-bit error position,
every address, every FSM state, every protocol rule stated in `docs/SPEC.md`, for all data values by
proof and for hundreds of thousands of transactions by simulation, on RTL and on gates.

Not covered: timing-annotated (SDF) gate simulation, the Tiny Tapeout wrapper and FPGA top at gate
level, triple-or-more upsets (out of scope for SECDED by definition), and anything on real silicon.

## Running it

```bash
.venv/bin/pytest -q                      # everything, short soak (under a minute)
make -C tb/sv verilator SOAK=200000      # long soak
make -C tb/sv icarus SEED=7              # other seed / simulator
make -C tb/sv cov                        # coverage table, lists any missed point
make -C tb/formal                        # both proofs + vacuity guard
make -C tb/gls                           # both gate-level runs
```
