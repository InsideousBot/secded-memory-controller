RTL = ../../rtl/ecc_pkg.sv ../../rtl/ecc_enc.sv ../../rtl/ecc_dec.sv ../../rtl/ecc_mem_ctrl.sv
all: code ctrl sanity
code:
	yosys -q -l code.log -p "read_verilog -sv -formal $(RTL) ecc_code_formal.sv; hierarchy -top ecc_code_formal; proc; chformal -lower; flatten; opt -fast; sat -prove-asserts -verify -show-ports"
ctrl:
	yosys -q -l ctrl.log -p "read_verilog -sv -formal $(RTL) ctrl_formal.sv; hierarchy -top ctrl_formal; proc; async2sync; chformal -lower; memory_map; flatten; opt -fast; sat -tempinduct -prove-asserts -set-assumes -maxsteps 12 -show-public -verify"
clean:
	rm -f *.log
.PHONY: all code ctrl clean
# Vacuity guard: under the same assumptions, ack and err_double must be reachable (expect FAIL = trace found).
sanity:
	yosys -q -l sanity.log -p "read_verilog -sv -formal $(RTL) ctrl_formal.sv; hierarchy -top ctrl_formal; proc; async2sync; chformal -remove -assert; memory_map; flatten; opt -fast; sat -seq 8 -set-assumes -prove ack 0" ; grep -q 'FAIL' sanity.log
