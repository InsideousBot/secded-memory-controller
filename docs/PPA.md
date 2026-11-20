# Synthesis, timing and PPA — sky130A, LibreLane 3.0.17

Flow: `asic/config.json` through LibreLane (Yosys synthesis, OpenROAD place/CTS/route,
OpenSTA signoff at 9 corners, Magic/KLayout DRC, Netgen LVS) in Docker. Default floorplan,
default (fallback) SDC, which assumes 20 % of the period as input/output external delay.

Run it: `cd asic && ../.venv/bin/librelane --docker-no-tty --dockerized --pdk sky130A config.json`
(about 5 minutes on an M-series Mac after the first PDK download).

## Gate count (Yosys, generic cells, pre-layout)

| Module | Cells | Of which |
|---|---|---|
| ecc_enc | 84 | 83 XOR/XNOR |
| ecc_dec | 143 | 80 XOR/XNOR, 60 AND/NAND (syndrome compare) |
| ecc_mem_ctrl (own logic) | 1383 | 624 memory flops, 621 read-mux cells, 75 control flops |
| **Total** | **1694** | |

The ECC itself is 13 % of the design. The 16 x 39 flop memory and its 16:1 read mux are
the other 87 %. Depth is the only lever on area.

## Signoff results at 50 MHz (CLOCK_PERIOD = 20 ns)

| Metric | Value |
|---|---|
| Die area | 73,966 um² (0.074 mm²), 272 x 272 um |
| Std cells after PnR | 4,280 (incl. buffers, fill excluded) |
| Core utilisation | 71 % |
| Worst setup slack, slowest corner (ss, 100 C, 1.60 V, max RC) | +1.41 ns |
| Worst setup slack, typical corner (tt, 25 C, 1.80 V) | +10.16 ns |
| Worst hold slack | +0.12 ns |
| Setup / hold violations | 0 / 0 |
| Total power (vectorless, tt) | 13.1 mW (7.1 internal, 6.0 switching, ~0 leakage) |
| DRC (Magic, KLayout) / LVS | clean / clean |
| Max slew / max cap violations | 651 / 8 (internal nets at the ss corner; see notes) |

## Critical path

Register to register, at the slow corner:
`rd_word` flop -> decoder syndrome XOR tree -> syndrome-vs-position compare -> data correction
-> encoder XOR tree (re-encode for writeback) -> write-data mux -> memory flop.
Roughly 16 XOR/XNOR levels plus 2 mux levels. This is the WRITEBACK path: the controller
corrects and re-encodes in the same cycle.

At the typical corner the worst path is instead `addr` input -> 16:1 read mux -> `rd_word`,
because the fallback SDC charges 4 ns of input delay. That is a constraint artifact, not logic.

## Tradeoff tried: push the clock to 100 MHz (CLOCK_PERIOD = 10 ns)

| Corner | Slack at 20 ns | Slack at 10 ns | Implied Fmax |
|---|---|---|---|
| ss 100 C 1.60 V (max RC) | +1.41 ns | -2.52 ns | ~80 MHz |
| tt 25 C 1.80 V | +10.16 ns | +2.75 ns | ~138 MHz |
| ff -40 C 1.95 V | +12.05 ns | +4.53 ns | ~180 MHz |

Same critical path, 13.4 ns of arrival at ss (the 20 ns run showed 19.4 ns only because the
resizer padded a path that had slack to spare). Power scales to 29 mW at 100 MHz.
Area is unchanged. Decision: stay at 50 MHz. Tiny Tapeout clocks are tens of MHz, the design
closes with margin at every corner, and the 2.5 ns the ss corner lacks would need the
WRITEBACK path split into two cycles (register the corrected data, re-encode next cycle),
which buys nothing on a shuttle that will never clock it that fast.

## Notes for phase 4 (Tiny Tapeout)

- The slew/cap violations are on internal nets at the slow corner under the generic SDC and
  default resizer settings. Tiny Tapeout supplies its own constraints and flow config; re-check
  there before touching RTL.
- Memory is flops. 0.074 mm² is roughly 2 to 5 tiles depending on the shuttle's tile size.
  If the tile budget is tight, drop `ADDR_W` to 3; the ECC logic stays the same.
- One lint warning (unconnected `ovr` on the decoder's internal encoder) is intentional.
