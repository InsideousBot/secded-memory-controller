# FPGA prototype: iCEBreaker (Lattice iCE40UP5K, sg48, 12 MHz)

Phase 5 of ROADMAP.md with no board in hand: prove the design builds for an
FPGA with an open-source flow, report resources and Fmax, and ship a top that
is demonstrable the day a board shows up. Nothing here was run on hardware.

## Toolchain

Installed with Homebrew on 2026-11-20, alongside the existing yosys 0.71 and
Icarus 13 (nothing replaced):

```bash
brew install nextpnr-ice40 icestorm
```

| Tool | Version | Notes |
|---|---|---|
| nextpnr-ice40 | 0.11.1_2 | place, route, timing |
| icestorm (icepack, icetime, iceprog) | 1.1_1 | the bottle installs its chipdb under `share/icestorm/chipdb/`, where `icetime` does not look; `fpga/Makefile` passes `-C` explicitly |

## Files

| File | What |
|---|---|
| `fpga/top.sv` | `ecc_mem_ctrl` (DATA_W=32, ADDR_W=4) plus a built-in self-test FSM and LED drivers |
| `fpga/icebreaker.pcf` | the five pins used, copied from the official [icebreaker.pcf](https://codeberg.org/icebreaker-fpga/icebreaker-verilog-examples/src/branch/main/icebreaker/icebreaker.pcf) (the GitHub organisation was archived in May 2026 and points to Codeberg) |
| `fpga/Makefile` | `synth`, `pnr`, `pack` (default), `time`, `prog`, `clean`; outputs in `fpga/build/` (git-ignored) |
| `tb/fpga/` | cocotb test of the top on Icarus, run by `.venv/bin/pytest -q tb/fpga` |

```bash
make -C fpga          # -> fpga/build/top.bin
make -C fpga time     # icetime report against the 12 MHz constraint
.venv/bin/pytest -q tb/fpga
```

## Built-in self-test

Runs once after reset and also at power-up (iCE40 flops configure to zero,
which is the FSM's starting state). All memory traffic goes through the core's
req/ack port; `req` is dropped in the ack cycle so the core never starts an
unintended second operation.

1. Write `{8{addr}}` to all 16 addresses.
2. Read all 16 back; any data mismatch or error flag sets `fail`.
3. Rewrite word 5 with a two-bit inject mask (codeword bits 3 and 20), read
   it: expect `err_double` and no `err_single`. This also sets the core's
   sticky `fault`.
4. Rewrite word 3 with a one-bit inject mask (codeword bit 7), read it: expect
   the right data, `err_single` and no `err_double`. The core then writes the
   corrected word back.
5. Done. About 95 clock cycles.

The double-bit test runs before the single-bit one on purpose: the single's
correction writeback lands in the cycle after its read, and the inject mask
must already be zero then. Putting the single last means that cycle is spent
in `DONE`, with `inject = 0`, with no extra wait state.

### How corruption is injected

The core is instantiated with `INJECT=1`, which enables its `inject` port: a
39-bit mask XORed into every memory write (see `docs/SPEC.md`). The top drives
it with the two masks above only during the two rewrites and zero otherwise.
So the corrupted codewords really are stored in block RAM and really are
decoded by the fabric: on hardware the green LED proves the write path, the
16x39 memory, single-bit correction with writeback and double-bit detection
with the sticky fault, all at 12 MHz. No simulation-only code is in the top.

The cocotb test additionally pokes a bit into `u_ctrl.mem` during the clean
read sweep and checks the pass LED stays off, so the compare logic is known to
be able to fail.

## LED legend

| Board LED | Pin | Signal | Meaning |
|---|---|---|---|
| green `LEDG_N` (on-board, active low) | 37 | `~(done && !fail)` | pass |
| red `LEDR_N` (on-board, active low) | 11 | `~fault` | the core's sticky double-bit fault flag |
| `LED1` (snap-off PMOD2 section, active high) | 26 | `busy \| hb[22]` | solid while the BIST runs, ~1.4 Hz heartbeat once done. Solid forever = hung |

Reset is the user button `BTN_N` (pin 10, active low) through a two-flop
synchroniser. Press it to rerun the BIST. LED polarity follows the official
`blink_count_shift` example, which inverts `LEDR_N`/`LEDG_N` and drives
`LED1..5` directly.

## Results (`make -C fpga`, clean build)

Utilisation from `fpga/build/pnr.log`, out of the UP5K totals:

| Resource | Used | Total | |
|---|---|---|---|
| Logic cells (LUT4 + DFF) | 335 | 5280 | 6% |
| of which SB_LUT4 (Yosys) | 315 | | |
| of which flops (Yosys, all SB_DFF* types) | 80 | | |
| SB_CARRY (Yosys) | 23 | | |
| Block RAM `SB_RAM40_4K` | 3 | 30 | 10% |
| SPRAM | 0 | 4 | |
| IO | 5 | 39 | |
| Global buffer | 1 | 8 | |
| PLL | 0 | 1 | not needed |

The 16x39 flop array in `ecc_mem_ctrl` was inferred as block RAM: Yosys
`memory_libmap` mapped `top.u_ctrl.mem` onto three 4 kbit EBRs (16-bit wide
each, 39 bits needs three), not logic.

Timing, 12 MHz target, no PLL:

| Report | Fmax | Status |
|---|---|---|
| nextpnr-ice40 (`--freq 12`) | 26.98 MHz | PASS at 12.00 MHz |
| icetime (`make -C fpga time`) | 26.11 MHz, 38.30 ns | 83.33 ns constraint PASSED |

Critical path: block RAM read data through the SECDED decoder (syndrome,
correction) into the `rdata` register and the writeback encoder. It is the
same path the sky130 run in `docs/PPA.md` reports, just slower on iCE40 LUTs.

## Flashing, if a board exists

Untested here, no board. With the iCEBreaker on USB:

```bash
make -C fpga prog
```

which runs `iceprog fpga/build/top.bin` (writes the SPI flash; the FPGA
reconfigures on its own). Expected: green LED on (pass), red LED on (the sticky fault from the
double-bit test, by design), LED1 blinking. Press the button to rerun.
On macOS, iceprog may need the FTDI driver unloaded or libftdi permissions; see
the icestorm README if it reports "Can't find iCE FTDI USB device".

## Not verified without hardware

- Anything electrical: pin polarity, the button, actual LED behaviour, and
  whether the 12 MHz oscillator path meets timing on silicon rather than in
  the timing model.
- `iceprog` on this machine.
