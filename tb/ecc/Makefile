SIM ?= icarus
TOPLEVEL_LANG = verilog
RTL = $(PWD)/../../rtl
VERILOG_SOURCES = $(RTL)/ecc_pkg.sv $(RTL)/ecc_enc.sv $(RTL)/ecc_dec.sv $(RTL)/ecc_mem_ctrl.sv
COCOTB_TOPLEVEL = ecc_mem_ctrl
COCOTB_TEST_MODULES = test_mem_ctrl,test_uvm
include $(shell cocotb-config --makefiles)/Makefile.sim
