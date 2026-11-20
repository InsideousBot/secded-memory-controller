# ecc_mem_ctrl — Specification

SECDED-protected memory block. Corrects any single flipped bit on read and writes the
corrected word back (scrub-on-read). Detects any double flip and raises a sticky fault.

## Parameters
| Name | Default | Meaning |
|---|---|---|
| `DATA_W` | 32 | Data width. Check bits `P = clog2(DATA_W + clog2(DATA_W) + 1)` (6 for 32). |
| `ADDR_W` | 4 | Depth = 2^ADDR_W words. |
| `INJECT` | 0 | Test hook: 1 enables the `inject` port. At 0 the XOR folds away and the port is unused. |

Stored word is `W = DATA_W + P + 1` bits: `{ovr, par[P-1:0], data[DATA_W-1:0]}`.
`par` are Hamming check bits over the standard layout (data bit k sits at the k-th
non-power-of-two codeword position, see `ecc_pkg::data_pos`); `ovr` is the parity of
`{par, data}`.

## Ports
| Port | Dir | Width | Meaning |
|---|---|---|---|
| `clk`, `rst_n` | in | 1 | Sync, active-low reset. Memory contents are not reset. |
| `req` | in | 1 | Request. Hold high, with `we/addr/wdata`, until `ack`. |
| `we` | in | 1 | 1 = write, 0 = read |
| `addr` | in | ADDR_W | |
| `wdata` | in | DATA_W | |
| `fault_clr` | in | 1 | Clears `fault` |
| `inject` | in | W | Test hook, default `'0`: XORed into every memory write when `INJECT=1` (Tiny Tapeout wrapper uses it for on-silicon error injection). |
| `ack` | out | 1 | One-cycle pulse when the op completes |
| `rdata` | out | DATA_W | Valid with `ack` on a read; holds until the next read |
| `err_single` | out | 1 | With `ack`: a bit was corrected, `rdata` is good |
| `err_double` | out | 1 | With `ack`: uncorrectable, `rdata` is not trustworthy |
| `fault` | out | 1 | Sticky `err_double`; cleared by `fault_clr` |

## Timing
Write: `req` sampled in IDLE, memory written on that edge, `ack` the next cycle.
Read: cycle 1 fetch, cycle 2 decode + `ack` (+ flags), cycle 3 writeback only if a
single-bit error was found. `req` is ignored while not IDLE, so a held `req` is simply
accepted later.

```
clk      _|‾|_|‾|_|‾|_|‾|_
req      ___/‾‾‾‾‾‾‾‾‾\____
we       ___\___________/    (read)
state    IDLE|CHECK|WB  |IDLE
ack      _________/‾‾‾\____
```

## FSM
| State | Does | Next |
|---|---|---|
| IDLE | write: `mem[addr] <= enc(wdata)`, ack. read: latch `mem[addr]`, `addr` | CHECK on read, else IDLE |
| CHECK | `rdata <= corrected`, ack, flags; `fault <= 1` on double | WRITEBACK if single, else IDLE |
| WRITEBACK | `mem[rd_addr] <= enc(corrected)` | IDLE |

## Decode rules
- `syn = par_recomputed ^ par_stored`, `perr = ^{ovr, par, data}` (overall parity mismatch)
- `perr=1`: single error. If `syn` names a data bit, flip it; otherwise a check bit flipped, data is fine.
- `perr=0, syn!=0`: double error.
- `perr=0, syn=0`: clean. Three or more flips are not guaranteed to be detected.

## Verification (phase 1 self-check)
`tb/ecc/test_mem_ctrl.py`: writes and reads every address, flips each of the 39 stored
bit positions via backdoor and checks correction and writeback, then a double flip,
sticky fault and `fault_clr`.
