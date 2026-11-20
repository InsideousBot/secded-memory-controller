# Mutation testing and stuck-at fault campaign

Seed 1, soak 1000 ops per run, bench `tb/sv/tb_ecc.sv` (RTL mutants: white-box checks on; gate faults: ports only).

## RTL mutation score (bench qualification)

| Mutants | Killed | Survived | Score | Not applied by Yosys (excluded) |
|---|---|---|---|---|
| 99 | 90 | 9 | 90.9 % | 1 |

Survivors:

| # | mode | wire | source |
|---|---|---|---|
| 0 | cnot1 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:17.38-17.49 |
| 12 | const1 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_dec.sv:22.40-22.65 |
| 25 | const0 | u_dec.u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 55 | const0 | u_dec.u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 56 | const1 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 58 | inv | rd_addr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:28.22-28.29 |
| 66 | const0 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:50.19-50.22 |
| 84 | const0 | u_enc.term | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:9.29-9.33 |
| 93 | cnot1 | - | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:40.33-40.51 |

Dangerous undetected (silent data corruption):

| # | mode | wire | source |
|---|---|---|---|
| 15 | const0 | wdata | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:10.29-10.34 |
| 94 | cnot1 | rdata | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:14.29-14.34 |

## Gate-level stuck-at faults (diagnostic coverage)

| Mutants | Killed | Survived | Score | Not applied by Yosys (excluded) |
|---|---|---|---|---|
| 200 | 197 | 3 | 98.5 % | 0 |

| Outcome | Count | Meaning |
|---|---|---|
| detected | 195 | host sees a flag / ack / fault difference |
| dangerous undetected | 2 | wrong data, flags as expected (silent) |
| masked | 3 | no observable effect at the ports |
| **diagnostic coverage** | **99.0 %** | detected / (detected + dangerous) |

Survivors:

| # | mode | wire | source |
|---|---|---|---|
| 6 | const1 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 56 | const0 | u_dec.u_enc.ovr | /Users/smaran/ecc-mem-ctrl/rtl/ecc_enc.sv:5.49-5.52 |
| 117 | const1 | - | ? |

Dangerous undetected (silent data corruption):

| # | mode | wire | source |
|---|---|---|---|
| 47 | const0 | enc_in | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.27-29.33 |
| 71 | const1 | cor | /Users/smaran/ecc-mem-ctrl/rtl/ecc_mem_ctrl.sv:29.22-29.25 |
