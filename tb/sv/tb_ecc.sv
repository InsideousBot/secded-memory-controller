// SystemVerilog lab bench for ecc_mem_ctrl: self-checking, white-box, exhaustive on error patterns.
// Runs on Verilator (with line/toggle coverage) and Icarus. See tb/sv/Makefile.
`timescale 1ns/1ps
module tb_ecc;
  import ecc_ref_pkg::*;

  logic clk = 0, rst_n = 0, req = 0, we = 0, fault_clr = 0;
  logic [3:0] addr = 0; logic [31:0] wdata = 0; logic [38:0] inject = 0;
  logic ack, err_single, err_double, fault; logic [31:0] rdata;
  always #5 clk = ~clk;

`ifdef GLS   // gate netlist: parameters already baked in, no hierarchical visibility
  ecc_mem_ctrl dut (.*);
`elsif MUTANT  // RTL-level mutant from yosys prep: parameters baked in, white-box still visible
  ecc_mem_ctrl dut (.*);
`else
  ecc_mem_ctrl #(.DATA_W(32), .ADDR_W(4), .INJECT(1)) dut (.*);
`endif
`ifdef NO_INJECT  // netlist without the inject port: clean traffic only
  localparam bit NOINJ = 1;
`else
  localparam bit NOINJ = 0;
`endif

  // ---------------------------------------------------------------- bookkeeping
  int errors = 0, checks = 0;
`define CHECK(cond, msg) begin checks++; if (!(cond)) begin errors++; $display("ERROR [%0t] %s", $time, msg); end end

  logic [38:0] ref_mem [16];
  bit ref_fault = 0;
  bit single_hit [39];
  bit double_hit [39][39];
  bit addr_hit [16];
  bit fsm_hit [4];
  int triple_detected = 0, triple_miscorrected = 0, soak_ops = 0;
  logic [31:0] last_rd; bit have_rd = 0;   // rdata must hold between reads (spec: "holds until the next read")

  // ---------------------------------------------------------------- protocol checker (black box)
  logic p_ack = 0, p_req = 0, pp_req = 0, p_fault = 0, p_clr = 0, p_rst = 0, p_we = 0;
  always @(negedge clk) begin
    if (p_rst && rst_n) begin
      `CHECK(!(ack && p_ack) || p_we, "consecutive acks that are not back-to-back writes")
      `CHECK(!(err_single || err_double) || ack, "error flag without ack")
      `CHECK(!(err_single && err_double), "err_single and err_double together")
      `CHECK(!err_double || fault, "err_double without fault")
      `CHECK(!p_fault || p_clr || fault_clr || fault, "fault cleared without fault_clr")
      `CHECK(!ack || req || p_req || pp_req, "ack without a request")
    end
`ifndef GLS
    if (rst_n) fsm_hit[int'(dut.state)] = 1;
`endif
    p_ack <= ack; pp_req <= p_req; p_req <= req; p_fault <= fault; p_clr <= fault_clr; p_rst <= rst_n; p_we <= we;
  end

  // ---------------------------------------------------------------- driver + scoreboard
  task automatic check_mem(input [3:0] a, input string ctx);
`ifndef GLS
    `CHECK(dut.mem[a] === ref_mem[a], $sformatf("%s: stored word @%0d dut=%h ref=%h", ctx, a, dut.mem[a], ref_mem[a]))
`endif
  endtask

  // One transaction through the port. Predicts with the tabulated reference code, checks flags,
  // rdata, fault and (after a settle cycle when gap=1) the stored word itself.
  task automatic op(input bit w, input [3:0] a, input [31:0] d, input [38:0] inj, input bit clr, input bit gap,
                    output logic [31:0] rd, output bit s, output bit dbl);
    logic [31:0] ed; bit es, edbl;
    @(negedge clk);
    if (clr) begin fault_clr <= 1; @(negedge clk); fault_clr <= 0; ref_fault = 0; end
    req <= 1; we <= w; addr <= a; wdata <= d; inject <= inj;
    @(negedge clk);
    while (!ack) @(negedge clk);
    req <= 0; inject <= 0;
    rd = rdata; s = err_single; dbl = err_double;
    if (w) begin
      ref_mem[a] = ref_encode(d) ^ inj;
      `CHECK(!s && !dbl, "error flag on a write")
      if (have_rd) `CHECK(rdata === last_rd, "rdata changed on a write")
    end else begin
      last_rd = rd; have_rd = 1;
      {es, edbl, ed} = ref_decode(ref_mem[a]);
      if (es) ref_mem[a] = ref_encode(ed);
      if (edbl) ref_fault = 1;
      `CHECK(s == es && dbl == edbl, $sformatf("flags @%0d got s=%0b d=%0b expected s=%0b d=%0b", a, s, dbl, es, edbl))
      if (!edbl) `CHECK(rd == ed, $sformatf("rdata @%0d got %h expected %h", a, rd, ed))
      addr_hit[a] = 1;
    end
    `CHECK(fault == ref_fault, $sformatf("fault got %0b expected %0b", fault, ref_fault))
    if (gap) begin @(negedge clk); check_mem(a, w ? "write" : "read"); end
  endtask

  task automatic wr(input [3:0] a, input [31:0] d, input [38:0] inj, input bit clr);
    logic [31:0] r; bit s, dd; op(1, a, d, inj, clr, 1, r, s, dd);
  endtask
  task automatic rd(input [3:0] a, output logic [31:0] r, output bit s, output bit dd);
    op(0, a, 0, 0, 0, 1, r, s, dd);
  endtask

  // ---------------------------------------------------------------- tests
  task automatic t_patterns();
    logic [31:0] pats [6] = '{32'h0, 32'hFFFFFFFF, 32'hAAAAAAAA, 32'h55555555, 32'h00000001, 32'h80000000};
    logic [31:0] r; bit s, d;
    foreach (pats[i]) begin
      for (int a = 0; a < 16; a++) wr(a, pats[i], 0, 0);
      for (int a = 0; a < 16; a++) begin rd(a, r, s, d); `CHECK(r == pats[i] && !s && !d, "pattern readback") end
    end
    for (int a = 0; a < 16; a++) wr(a, 32'h1 << (a * 2), 0, 0);            // walking one
    for (int a = 0; a < 16; a++) begin rd(a, r, s, d); `CHECK(r == (32'h1 << (a * 2)), "walking-one readback") end
    $display("patterns: done");
  endtask

  task automatic t_single_exhaustive();
    logic [31:0] data, r; bit s, d; int a;
    for (int w = 0; w < 4; w++) begin
      data = $urandom;
      for (int b = 0; b < 39; b++) begin
        a = (w * 39 + b) % 16;
        wr(a, data, 39'd1 << b, 0);
        rd(a, r, s, d); `CHECK(s && !d && r == data, $sformatf("single bit %0d not corrected", b))
        rd(a, r, s, d); `CHECK(!s && !d && r == data, $sformatf("single bit %0d not scrubbed", b))
        single_hit[b] = 1;
      end
    end
    $display("single-bit: 39 positions x 4 words corrected and scrubbed");
  endtask

  task automatic t_double_exhaustive();
    logic [31:0] data, r; bit s, d; int n = 0;
    for (int w = 0; w < 2; w++) begin
      data = $urandom;
      for (int i = 0; i < 39; i++) for (int j = i + 1; j < 39; j++) begin
        wr(w * 7 + 1, data, (39'd1 << i) | (39'd1 << j), 1);      // clr the previous fault first
        rd(w * 7 + 1, r, s, d); `CHECK(!s && d && fault, $sformatf("double %0d,%0d not detected", i, j))
        double_hit[i][j] = 1; n++;
      end
    end
    wr(1, 0, 0, 1); wr(8, 0, 0, 0);
    $display("double-bit: %0d pairs x 2 words detected, fault set and cleared", n / 2);
  endtask

  task automatic t_triple();
    logic [31:0] data, r; bit s, d; logic [38:0] m; int i, j, k;
    for (int t = 0; t < 300; t++) begin
      data = $urandom; i = $urandom % 39; do j = $urandom % 39; while (j == i); do k = $urandom % 39; while (k == i || k == j);
      m = (39'd1 << i) | (39'd1 << j) | (39'd1 << k);
      wr(3, data, m, 1);
      rd(3, r, s, d);
      `CHECK(s || d, "triple-bit error read as clean")
      if (d) triple_detected++; else if (r != data) triple_miscorrected++;
    end
    wr(3, 0, 0, 1);
    $display("triple-bit: 300 patterns, %0d flagged double, %0d silently miscorrected, 0 read as clean", triple_detected, triple_miscorrected);
  endtask

  task automatic t_protocol();
    logic [31:0] r, exp; bit s, d; int acks;
    // a) early req drop on a read: the read still completes
    wr(4, 32'hC0FFEE00, 0, 0);
    @(negedge clk); req <= 1; we <= 0; addr <= 4; @(negedge clk); req <= 0;
    acks = 0; repeat (3) begin @(negedge clk); if (ack) begin acks++; `CHECK(rdata == 32'hC0FFEE00, "early-drop read data") end end
    `CHECK(acks == 1, "early-drop read did not ack exactly once")
    have_rd = 0;  // manual reads above bypass op(): re-arm the hold check
    // b) fault_clr held high through a double-error read: set wins that cycle, clear wins the next
    if (!NOINJ) begin
    wr(5, 32'h12345678, 39'b11, 0);
    @(negedge clk); fault_clr <= 1; req <= 1; we <= 0; addr <= 5;
    @(negedge clk); while (!ack) @(negedge clk); req <= 0;
    `CHECK(err_double && fault, "coincident clr: set should win in the ack cycle")
    @(negedge clk); `CHECK(!fault, "coincident clr: fault should clear the cycle after")
    fault_clr <= 0; ref_fault = 0; have_rd = 0; wr(5, 32'h12345678, 0, 0);
    end
    // c) reset in the middle of a read: no ack, memory retained
    wr(6, 32'hDEADBEEF, 0, 0);
    @(negedge clk); req <= 1; we <= 0; addr <= 6;
    @(negedge clk); rst_n <= 0; req <= 0;
    @(negedge clk); `CHECK(!ack && !err_single && !err_double && !fault, "outputs not quiet in reset")
    rst_n <= 1; repeat (3) begin @(negedge clk); `CHECK(!ack, "ack after mid-op reset") end
    check_mem(6, "after mid-op reset");
    rd(6, r, s, d); `CHECK(r == 32'hDEADBEEF && !s && !d, "read after mid-op reset")
    // d) req held high across consecutive writes: one ack per write, none extra
    @(negedge clk); req <= 1; we <= 1; acks = 0;
    for (int i = 0; i < 5; i++) begin
      addr <= i; wdata <= 32'h1000 + i;
      @(negedge clk); while (!ack) @(negedge clk); acks++; ref_mem[i] = ref_encode(32'h1000 + i);
    end
    req <= 0; @(negedge clk); @(negedge clk); `CHECK(!ack, "extra ack after req released")
    `CHECK(acks == 5, "held-req writes: wrong ack count")
    for (int i = 0; i < 5; i++) begin rd(i, r, s, d); `CHECK(r == 32'h1000 + i, "held-req write data") end
    // e) back-to-back traffic with no gap, then audit every stored word
    for (int i = 0; i < 64; i++) begin
      if ($urandom % 2) op(1, $urandom % 16, $urandom, 0, 0, 0, r, s, d); else op(0, $urandom % 16, 0, 0, 0, 0, r, s, d);
    end
    @(negedge clk); @(negedge clk);
    for (int a = 0; a < 16; a++) check_mem(a, "after back-to-back");
    // f) writes while fault is set leave it set
    if (!NOINJ) begin
    wr(7, 32'h0, 39'b101, 1); rd(7, r, s, d); `CHECK(d && fault, "setup fault")
    wr(8, 32'h55, 0, 0); `CHECK(fault, "write cleared fault")
    wr(7, 32'h0, 0, 1); `CHECK(!fault, "fault_clr")
    end
    $display("protocol: early drop, coincident clr, mid-op reset, held req, back-to-back, fault persistence");
  endtask

  task automatic t_soak(input int n);
    logic [31:0] r; bit s, d; int k; logic [38:0] m; int i, j;
    for (int t = 0; t < n; t++) begin
      k = $urandom % 100;
      if (k < 30 || (NOINJ && k < 38)) wr($urandom % 16, $urandom, 0, 0);
      else if (k < 36) wr($urandom % 16, $urandom, 39'd1 << ($urandom % 39), 0);
      else if (k < 38) begin i = $urandom % 39; do j = $urandom % 39; while (j == i); wr($urandom % 16, $urandom, (39'd1 << i) | (39'd1 << j), 0); end
      else if (k < 43) op(0, $urandom % 16, 0, 0, 1, 1, r, s, d);
      else rd($urandom % 16, r, s, d);
      soak_ops++;
    end
    $display("soak: %0d random transactions", soak_ops);
  endtask

  task automatic report();
    int ns = 0, nd = 0, na = 0;
    foreach (single_hit[i]) ns += single_hit[i];
    for (int i = 0; i < 39; i++) for (int j = i + 1; j < 39; j++) nd += double_hit[i][j];
    foreach (addr_hit[i]) na += addr_hit[i];
    if (!NOINJ) `CHECK(ns == 39, "coverage: not every single-bit position injected")
    if (!NOINJ) `CHECK(nd == 741, "coverage: not every double-bit pair injected")
    `CHECK(na == 16, "coverage: not every address read")
`ifndef GLS
    `CHECK(fsm_hit[0] && fsm_hit[1] && fsm_hit[2] && !fsm_hit[3], "coverage: FSM states")
`endif
    $display("----------------------------------------------------------------");
    $display("functional coverage: singles %0d/39  doubles %0d/741  addresses %0d/16  FSM states %0d/3",
             ns, nd, na, int'(fsm_hit[0]) + int'(fsm_hit[1]) + int'(fsm_hit[2]));
    $display("checks %0d  errors %0d", checks, errors);
    $display("TB RESULT: %s", errors ? "FAIL" : "PASS");
    if (errors) $fatal(1, "tb_ecc failed");
    $finish;
  endtask

  initial begin  // watchdog: a hung DUT (no ack) is a failure, not a stall
    longint timeout; int soak_n;
    if (!$value$plusargs("soak=%d", soak_n)) soak_n = 20000;
    if (!$value$plusargs("timeout=%d", timeout)) timeout = 3_000_000 + longint'(soak_n) * 200;  // ns: ~20 cycles/op budget
    #(timeout);
    $display("ERROR watchdog: no $finish after %0d ns", timeout);
    $display("TB RESULT: FAIL");
    $fatal(1, "watchdog");
  end

  initial begin
    int seed, soak;
    if (!$value$plusargs("seed=%d", seed)) seed = 1;
    if (!$value$plusargs("soak=%d", soak)) soak = 20000;
    void'($urandom(seed));
    repeat (3) @(negedge clk); rst_n <= 1; @(negedge clk);
    `CHECK(!ack && !err_single && !err_double && !fault, "outputs not zero after reset")
    t_patterns();
    if (!NOINJ) begin t_single_exhaustive(); t_double_exhaustive(); t_triple(); end
    t_protocol(); t_soak(soak);
    report();
  end
endmodule
