# Tiny Tapeout wrapper — `tt_um_ecc_mem_ctrl`

`rtl/tt_um_ecc_mem_ctrl.sv` wraps `ecc_mem_ctrl` (DATA_W=32, ADDR_W=4) in the standard
Tiny Tapeout module interface and a byte-serial host protocol. Nothing is submitted; this
is the "ready through the pins" state. `tt/info.yaml` and `tt/docs/info.md` are the files
the TT template expects (template fields checked against `ttsky-verilog-template`, yaml_version 6).

## Pin map

| TT pin | Dir | Name | Meaning |
|---|---|---|---|
| `ui[7:0]` | in | DIN | Command / data byte |
| `uio[0]` | in | STB | Byte strobe: DIN is accepted on each rising edge (sampled by `clk`) |
| `uio[1]` | out | BUSY | Core op in flight; bytes sent while high are ignored |
| `uio[2]` | out | ERR_SINGLE | From the last READ: one bit was corrected |
| `uio[3]` | out | ERR_DOUBLE | From the last READ: uncorrectable, data not trustworthy |
| `uio[4]` | out | FAULT | Sticky ERR_DOUBLE, cleared by CLR |
| `uio[7:5]` | in | – | Unused (`uio_oe` is the constant `8'h1E`) |
| `uo[7:0]` | out | DOUT | Current byte of the last read result |

`ena` is ignored. `rst_n` is synchronous, active low; memory contents are not reset.
STB is edge-detected, so a slow host can hold it as long as it likes; it needs to be
high for at least one `clk` and low for at least one `clk` between bytes.

## Protocol

Command byte = `{addr[3:0], op[3:0]}`. Multi-byte values are LSB first.

| op | name | sequence | effect / timing |
|---|---|---|---|
| 1 | WRITE | `{a,1}` d0 d1 d2 d3 | `mem[a] = encode(d) ^ mask`, then `mask = 0`. BUSY for 2 clocks after d3. |
| 2 | READ | `{a,2}` | Decodes `mem[a]`. BUSY for 3 clocks (4 if a bit is scrubbed). Then DOUT = byte 0, `uio[3:2]` = flags. |
| 3 | NEXT | `3` | Rotates the 32-bit result by 8: DOUT shows byte 1, 2, 3, then 0 again. Result holds until the next READ. |
| 4 | CLR | `4` | Pulses `fault_clr`; FAULT is low 2 clocks after the byte. |
| 5 | INJ | `5` m0 m1 m2 m3 m4 | Loads the 39-bit inject mask (`m4[6:0]` are bits 38:32; `m4[7]` ignored). |
| 0, 6-15 | – | | Ignored. |

The address nibble is ignored by NEXT, CLR and INJ.

Mask bit positions follow the stored word `{ovr, par[5:0], data[31:0]}`: 0-31 data,
32-37 Hamming check bits, 38 overall parity. The mask is one-shot: it is applied to the
next WRITE only and never to the core's own scrub writeback, so an INJ followed by a READ
of a damaged word still scrubs that word cleanly.

### Worked example: write 0xDEADBEEF to address 3 with bit 7 flipped, read it back

| Bytes on DIN (one STB edge each) | What happens |
|---|---|
| `05 80 00 00 00 00` | INJ, mask = 1 << 7 |
| `31 EF BE AD DE` | WRITE addr 3; stored word is `encode(0xDEADBEEF) ^ 0x80`; mask cleared |
| `32` | READ addr 3; wait for BUSY low; DOUT = `EF`, ERR_SINGLE = 1, ERR_DOUBLE = 0 |
| `03` `03` `03` | DOUT = `BE`, `AD`, `DE` |
| `32` | READ again: DOUT = `EF`, ERR_SINGLE = 0 (the first read wrote the corrected word back) |

Double-bit demo: `05 08 00 10 00 00` (bits 3 and 20), write, read: ERR_DOUBLE = 1 and
FAULT = 1; FAULT stays until `04`.

## Inject-mask design choice

The core stores `encode(wdata)` and nothing else, so any error the wrapper could craft
on its write path (re-encoding, mangling `wdata`) still lands in memory as a valid
codeword: no detectable error is possible from outside. The 39-bit mask therefore has to
reach the core's memory write. Options:

1. Duplicate the core FSM inside the wrapper with an XOR on its write: ~40 lines of copied
   logic, two sources of truth. Rejected.
2. A 3-line hook in `ecc_mem_ctrl`: `parameter bit INJECT = 0`, an `inject` input with a
   default value of `'0`, and `^ (INJECT ? inject : '0)` on the memory write. With the
   parameter off (every other instantiation, the LibreLane run, `tb/ecc` where the core is
   the simulation top) the XOR constant-folds away and nothing changes; the default port
   value keeps Verilator `-Wall` quiet for callers that do not connect it. Chosen.

The wrapper connects `.inject(we ? mask : '0)` so the mask only applies while a host
write is in flight. The hook costs 39 XOR cells in the core; the wrapper gate 39 ANDs.

## Yosys

```
yosys -p "read_verilog -sv rtl/ecc_pkg.sv rtl/ecc_enc.sv rtl/ecc_dec.sv rtl/ecc_mem_ctrl.sv rtl/tt_um_ecc_mem_ctrl.sv; synth -top tt_um_ecc_mem_ctrl; stat"
```

Clean (no errors or warnings besides ABC's usual "network is combinational"). Generic cells:

| Module | Cells | Notes |
|---|---|---|
| ecc_enc | 84 | |
| ecc_dec (incl. its ecc_enc) | 143 | |
| ecc_mem_ctrl own logic | 1422 | 1383 before the hook + 39 inject XORs |
| tt_um_ecc_mem_ctrl own logic | 329 | 128 flops (40 mask, 32 wdata, 32 result, control), 39 inject ANDs, shift/rotate muxes |
| **Total** | **2062** | 1694 for the bare core (docs/PPA.md) |

## Tile estimate

The bare core placed at 71 % utilisation on sky130 in 0.074 mm² (`docs/PPA.md`), i.e.
about 0.0525 mm² of standard cells. The wrapper adds 22 % more generic cells, so expect
about 0.064 mm² of cells and 0.09 mm² of die at the same utilisation.

| Tile size | Tile area | Tiles needed at 71 % | `tiles:` to request |
|---|---|---|---|
| 160 x 100 um (older shuttles) | 0.016 mm² | 5.6 | 3x2 tight, 4x2 safe |
| 167 x 108 um (template comment, sky130) | 0.018 mm² | 5.0 | 3x2 tight, 4x2 safe |
| 202 x 155 um (newer shuttles) | 0.031 mm² | 2.9 | 2x2 |

The TT flow places less densely than 71 % by default, so `tt/info.yaml` asks for 4x2;
read the utilisation the `gds` action reports and drop to 3x2 if it is comfortably under
60 %. The 16 x 39 flop memory is 87 % of the area; `ADDR_W=3` would nearly halve the bill.

## Testing

`tb/tt/test_tt.py` drives only the TT pins (no `dut.mem` backdoor) and predicts every read
with `tb/ecc/ecc_model.py`: all 16 addresses round-trip, each of the 39 single-bit
positions is injected, corrected and shown to be scrubbed on the second read, a double
flip raises ERR_DOUBLE and sticky FAULT, a following write is clean (one-shot mask), CLR
clears FAULT. Run it with `.venv/bin/pytest -q tb/tt` or `make -C tb/tt`.

## How to actually submit (not done)

1. On GitHub open `TinyTapeout/ttsky-verilog-template` (sky130 shuttles; the TT site lists
   the template for the currently open shuttle), click "Use this template", name the repo
   `tt_um_ecc_mem_ctrl`, enable Actions on it.
2. Copy `rtl/ecc_pkg.sv ecc_enc.sv ecc_dec.sv ecc_mem_ctrl.sv tt_um_ecc_mem_ctrl.sv` into
   `src/`, `tt/info.yaml` to `info.yaml`, `tt/docs/info.md` to `docs/info.md`.
3. Copy `tb/tt/test_tt.py` and `tb/ecc/ecc_model.py` into `test/` (change the
   `sys.path` line to the same directory), set `PROJECT_SOURCES` in `test/Makefile` to the
   five source files and `COCOTB_TEST_MODULES`/`MODULE` to `test_tt`.
4. Push. The `gds` action hardens the design with OpenLane and uploads GDS, utilisation
   and timing; `test` runs the cocotb test on RTL and on the gate-level netlist; `docs`
   renders the datasheet. Fix anything red (too dense: bump `tiles`; the gate-level test
   needs reset-defined outputs, which this wrapper has).
5. On app.tinytapeout.com sign in with GitHub, submit the repo to the open shuttle, then
   buy the tiles in the TT shop at the per-tile price the shuttle page lists (ROADMAP's
   guess was ~$50 per tile with a $100 minimum; confirm there) before the deadline. Order
   the demo board with it if you want to run the byte sequences above on the chip.
