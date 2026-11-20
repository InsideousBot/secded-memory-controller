SIM ?= icarus
TOPLEVEL_LANG = verilog
RTL = $(PWD)/../../rtl
VERILOG_SOURCES = $(RTL)/ecc_pkg.sv $(RTL)/ecc_enc.sv $(RTL)/ecc_dec.sv $(RTL)/ecc_mem_ctrl.sv $(PWD)/../../fpga/top.sv
COCOTB_TOPLEVEL = top
COCOTB_TEST_MODULES = test_top
include $(shell cocotb-config --makefiles)/Makefile.sim
