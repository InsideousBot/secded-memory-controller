# Mutation testing and stuck-at fault campaign

Seed 2, soak 1000 ops per run, bench `tb/sv/tb_ecc.sv` (RTL mutants: white-box checks on; gate faults: ports only).

## RTL mutation score (bench qualification)

| Mutants | Killed | Survived | Score | Not applied by Yosys (excluded) |
|---|---|---|---|---|
| 147 | 132 | 15 | 89.8 % | 3 |

Survivors:

| # | mode | wire | source |
|---|---|---|---|
| 20 | cnot0 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:22.17-22.20 |
| 22 | cnot1 | u_dec.u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 28 | const0 | u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 43 | cnot1 | u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 60 | cnot1 | u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 72 | inv | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 80 | const0 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 87 | cnot1 | u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 92 | const1 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_dec.sv:22.40-22.65 |
| 106 | const0 | u_dec.u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 116 | cnot1 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:44.9-44.15 |
| 137 | cnot1 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_dec.sv:18.27-18.31 |
| 143 | inv | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:51.15-51.17 |
| 146 | const1 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 148 | cnot0 | rd_addr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:28.22-28.29 |

Dangerous undetected (silent data corruption):

| # | mode | wire | source |
|---|---|---|---|
| 7 | const1 | cor | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.22-29.25 |

## Gate-level stuck-at faults (diagnostic coverage)

| Mutants | Killed | Survived | Score | Not applied by Yosys (excluded) |
|---|---|---|---|---|
| 300 | 297 | 3 | 99.0 % | 0 |

| Outcome | Count | Meaning |
|---|---|---|
| detected | 290 | host sees a flag / ack / fault difference |
| dangerous undetected | 7 | wrong data, flags as expected (silent) |
| masked | 3 | no observable effect at the ports |
| **diagnostic coverage** | **97.6 %** | detected / (detected + dangerous) |

Survivors:

| # | mode | wire | source |
|---|---|---|---|
| 13 | const1 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 14 | const0 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 290 | const0 | - | ? |

Dangerous undetected (silent data corruption):

| # | mode | wire | source |
|---|---|---|---|
| 72 | const1 | enc_in | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.27-29.33 |
| 75 | const0 | rdata | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:14.29-14.34 |
| 160 | const0 | rdata | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:14.29-14.34 |
| 179 | const0 | cor | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.22-29.25 |
| 221 | const0 | wdata | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:10.29-10.34 |
| 239 | const0 | enc_in | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.27-29.33 |
| 264 | const0 | cor | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.22-29.25 |
