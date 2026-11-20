// Protocol properties of the controller, proved by k-induction with Yosys `sat -tempinduct`.
// Environment: reset in the first cycle only; req, once raised, is held until ack.
module ctrl_formal (
  input logic clk, rst_n, req, we, fault_clr,
  input logic [3:0] addr, input logic [31:0] wdata
);
  logic ack, err_single, err_double, fault; logic [31:0] rdata;
  ecc_mem_ctrl dut (.clk(clk), .rst_n(rst_n), .req(req), .we(we), .addr(addr), .wdata(wdata), .fault_clr(fault_clr),
                    .ack(ack), .rdata(rdata), .err_single(err_single), .err_double(err_double), .fault(fault));

  logic [2:0] wait_cnt = 0;
  always_ff @(posedge clk) wait_cnt <= (req && !ack) ? wait_cnt + 1 : 0;

  always_comb assume (rst_n == !$initstate);              // reset only in cycle 0
  always_ff @(posedge clk) if (!$initstate) assume (!($past(req) && !$past(ack)) || req);  // hold req until ack

  always_ff @(posedge clk) if (!$initstate && $past(rst_n)) begin
    assert (!(ack && $past(ack)) || $past(we));             // consecutive acks only for back-to-back writes
    assert (!(err_single || err_double) || ack);            // flags only with ack
    assert (!(err_single && err_double));
    assert (!err_double || fault);                          // double sets fault in the same cycle
    assert (!$past(fault) || $past(fault_clr) || fault);    // fault only clears via fault_clr
    assert (!ack || $past(req) || $past(req, 2));           // no ack without a request
    assert (wait_cnt <= 3);                                 // ack within 3 cycles of req (write 1, read 2, +writeback)
  end
endmodule
