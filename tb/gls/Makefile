# Gate-level simulation: the SystemVerilog bench (tb/sv) against real gates instead of RTL.
RTL  = ../../rtl/ecc_pkg.sv ../../rtl/ecc_enc.sv ../../rtl/ecc_dec.sv ../../rtl/ecc_mem_ctrl.sv
TB   = ../sv/ecc_ref_pkg.sv ../sv/tb_ecc.sv
RUN  = ../../asic/runs/RUN_2026-11-20_06-02-30/final
PDKV = $(wildcard $(HOME)/.ciel/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/verilog)
SOAK ?= 3000

all: synth pnl

# 1. Yosys generic-gate netlist with the inject hook enabled: full bench incl. all error patterns.
synth.v: $(RTL)
	yosys -q -p "read_verilog -sv $(RTL); chparam -set INJECT 1 ecc_mem_ctrl; synth -top ecc_mem_ctrl; write_verilog -noattr synth.v"
synth: synth.v
	iverilog -g2012 -DGLS -o synth.vvp synth.v $(TB)
	vvp -n synth.vvp +soak=$(SOAK)

# 2. sky130 post-layout netlist from the signoff run (built before the inject hook existed, so
#    clean traffic + protocol only), with the PDK's functional cell models and unit delays.
pnl:
	iverilog -g2012 -DGLS -DNO_INJECT -DFUNCTIONAL -DUNIT_DELAY=\#1 -o pnl.vvp \
	  $(PDKV)/primitives.v $(PDKV)/sky130_fd_sc_hd.v $(RUN)/nl/ecc_mem_ctrl.nl.v $(TB)
	vvp -n pnl.vvp +soak=$(SOAK)

clean:
	rm -f synth.v *.vvp
.PHONY: all synth pnl clean
