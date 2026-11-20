RTL  = ../../rtl/ecc_pkg.sv ../../rtl/ecc_enc.sv ../../rtl/ecc_dec.sv ../../rtl/ecc_mem_ctrl.sv
SRC  = $(RTL) ecc_ref_pkg.sv tb_ecc.sv
SEED ?= 1
SOAK ?= 20000

all: verilator icarus cov

verilator: obj_dir/Vtb_ecc
	obj_dir/Vtb_ecc +seed=$(SEED) +soak=$(SOAK) +verilator+seed+$(SEED) +verilator+rand+reset+2

obj_dir/Vtb_ecc: $(SRC)
	verilator --binary --timing --assert --coverage -Wno-fatal -Wno-WIDTH --top-module tb_ecc -o Vtb_ecc $(SRC)

icarus: $(SRC)
	iverilog -g2012 -o tb_ecc.vvp $(SRC)
	vvp -n tb_ecc.vvp +seed=$(SEED) +soak=$(SOAK)

# Line + toggle coverage of the RTL only (the bench is excluded; ecc_pkg has only constant functions).
cov: coverage.dat
	verilator_coverage --annotate cov_annot --annotate-all --annotate-min 1 coverage.dat > /dev/null
	@for f in ecc_enc.sv ecc_dec.sv ecc_mem_ctrl.sv; do \
	  tot=$$(grep -cE '^[ %][0-9]{6}' cov_annot/$$f); miss=$$(grep -cE '^%[0-9]{6}' cov_annot/$$f); \
	  awk -v f=$$f -v t=$$tot -v m=$$miss 'BEGIN{printf "%-16s points %4d  covered %4d  (%.1f%%)\n", f, t, t-m, 100*(t-m)/t}'; done
	@grep -hE '^%[0-9]{6}' cov_annot/ecc_*.sv | sed 's/^/  MISSED: /' | head -20

# Regenerate the tabulated reference code (independent of the RTL).
gen:
	python3 -c "POS=[p for p in range(1,64) if p&(p-1)][:32]; H=[sum(1<<k for k in range(32) if POS[k]>>j&1) for j in range(6)]; print('H =', [hex(h) for h in H]); print('POS =', POS)"
	@echo "paste into ecc_ref_pkg.sv if the code ever changes (it should not)"

coverage.dat: verilator

clean:
	rm -rf obj_dir tb_ecc.vvp coverage.dat cov_annot
.PHONY: all verilator icarus cov gen clean
