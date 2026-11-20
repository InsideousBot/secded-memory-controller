# Open-source iCE40 flow for the iCEBreaker (UP5K, sg48, 12 MHz).
# Tools: yosys, nextpnr-ice40, icestorm (icepack, icetime, iceprog), all from Homebrew.
TOP   = top
RTL   = ../rtl
SRCS  = $(RTL)/ecc_pkg.sv $(RTL)/ecc_enc.sv $(RTL)/ecc_dec.sv $(RTL)/ecc_mem_ctrl.sv top.sv
B     = build
PCF   = icebreaker.pcf
# Homebrew's icetime does not find its own chipdb; point it there explicitly.
CHIPDB ?= $(shell brew --prefix icestorm)/share/icestorm/chipdb/chipdb-5k.txt

.PHONY: all synth pnr pack time prog clean
all: pack

$(B)/$(TOP).json: $(SRCS) | $(B)
	yosys -q -l $(B)/synth.log -p 'read_verilog -sv $(SRCS); synth_ice40 -top $(TOP) -json $@'
$(B)/$(TOP).asc: $(B)/$(TOP).json $(PCF)
	nextpnr-ice40 --up5k --package sg48 --pcf $(PCF) --freq 12 --json $< --asc $@ -l $(B)/pnr.log -q
$(B)/$(TOP).bin: $(B)/$(TOP).asc
	icepack $< $@
$(B):
	mkdir -p $@

synth: $(B)/$(TOP).json
pnr:   $(B)/$(TOP).asc
pack:  $(B)/$(TOP).bin
time:  $(B)/$(TOP).asc
	icetime -C $(CHIPDB) -d up5k -P sg48 -p $(PCF) -c 12 -t $<
prog:  $(B)/$(TOP).bin   # untested: no board. iceprog needs the iCEBreaker on USB.
	iceprog $<
clean:
	rm -rf $(B)
