# SECDED memory controller

A radiation-aware SECDED memory controller for CubeSat avionics, taken from spec to
signed-off sky130 layout with open-source tools only. 32-bit data words are protected by
Hamming(39,32): single-bit upsets are corrected on read and scrubbed back to memory,
double-bit upsets are detected and latched as a sticky fault for firmware.

![Memory bit placement on the sky130 die, coloured by word](viz/placement.svg)

## Results

| Area | Result | Detail |
|---|---|---|
| RTL | 4 SystemVerilog files, parameterised `DATA_W` / `ADDR_W`, 3-state controller, req/ack port | [docs/SPEC.md](docs/SPEC.md) |
| Formal | SECDED code proven for all 2³² data words × all 2³⁹ error masks; controller protocol proven by k-induction; vacuity guard | [docs/VERIFICATION.md](docs/VERIFICATION.md) |
| Simulation | 29 M checks, 0 mismatches across Verilator and Icarus; 100 % line and toggle coverage; pyuvm constrained-random regression against a Python model | [docs/TEST_REPORT.md](docs/TEST_REPORT.md) |
| Gate level | Yosys netlist and sky130 post-layout netlist re-simulated, 1.1 M checks, 0 errors | [tb/gls](tb/gls) |
| Mutation and stuck-at | Yosys `mutate` campaign and stuck-at diagnostic coverage to find blind spots in the bench itself | [tb/mutate](tb/mutate) |
| ASIC, sky130A | 0.074 mm², 50 MHz with +1.41 ns setup slack at the slow corner, 13.1 mW, DRC and LVS clean (LibreLane 3) | [docs/PPA.md](docs/PPA.md) |
| Radiation | Monte Carlo ion strikes on the real placement: default placement allows single-ion double-bit upsets, 2-D word interleaving removes them at every radius tested | [docs/RADIATION.md](docs/RADIATION.md) |
| FPGA, iCE40UP5K | 335 / 5280 logic cells, 3 block RAMs, 27 MHz, on-board self-test with real error injection | [docs/FPGA.md](docs/FPGA.md) |
| Tiny Tapeout | Byte-serial wrapper with on-silicon error injection, ready for a shuttle submission | [docs/TT.md](docs/TT.md) |

The write-up is in [paper/main.pdf](paper/main.pdf) (IEEE format, LaTeX source alongside).

## How it works

Each stored word is `{ovr, par[5:0], data[31:0]}`: six Hamming check bits plus one overall
parity bit. On read, the decoder recomputes the syndrome and overall parity in one cycle:

| Overall parity mismatch | Syndrome | Meaning | Action |
|---|---|---|---|
| no | 0 | clean | return data |
| yes | any | single-bit error | correct, flag `err_single`, write the corrected word back next cycle |
| no | non-zero | double-bit error | flag `err_double`, set sticky `fault` |

A `parameter bit INJECT` adds an XOR mask on the memory write path so a testbench, the FPGA
self-test or the Tiny Tapeout host can plant real errors through the normal port. With the
parameter off the hook folds away to nothing.

Schematics rendered from the synthesised netlist: [encoder](viz/sch_enc.svg),
[decoder](viz/sch_dec.svg), [controller](viz/sch_top.svg).

## Layout

| Path | Contents |
|---|---|
| `rtl/` | `ecc_pkg.sv`, `ecc_enc.sv`, `ecc_dec.sv`, `ecc_mem_ctrl.sv`, Tiny Tapeout wrapper |
| `tb/ecc` | cocotb directed test, pyuvm random regression, bit-exact Python model |
| `tb/sv` | SystemVerilog self-checking bench with functional and code coverage |
| `tb/formal` | Yosys SAT proofs of the code and the controller |
| `tb/gls` | Gate-level simulation on the synthesised and post-layout netlists |
| `tb/mutate` | Mutation and stuck-at fault campaigns |
| `tb/rad` | Ion-strike Monte Carlo on the DEF placement and RTL replay |
| `tb/tt`, `tb/fpga` | Pin-level tests of the Tiny Tapeout wrapper and the FPGA top |
| `asic/` | LibreLane configuration for sky130A |
| `fpga/` | iCEBreaker top, pin constraints, yosys + nextpnr Makefile |
| `tt/` | Tiny Tapeout submission files |
| `docs/` | Spec, verification plan, test report, PPA, radiation, FPGA and TT notes |
| `paper/` | The paper and its figures |

## Run it

```bash
brew install icarus-verilog yosys verilator nextpnr-ice40 icestorm
python3 -m venv .venv && .venv/bin/pip install cocotb pyuvm pytest
.venv/bin/pytest -q            # every testbench: ~20 tests, a few minutes
make -C tb/formal all          # formal proofs only
make -C fpga                   # iCE40 bitstream in fpga/build/top.bin
```

The ASIC flow needs Docker and `pip install librelane`; see [docs/PPA.md](docs/PPA.md).

## Status

Design, verification, PPA and FPGA build are complete. Next step is submission to a
Tiny Tapeout shuttle; see [ROADMAP.md](ROADMAP.md).
