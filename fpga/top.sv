// iCEBreaker demo top: ecc_mem_ctrl plus a built-in self-test that runs once
// after reset (and at power-up, since iCE40 flops configure to zero).
//   LEDG_N (green)      pass:  every read behaved exactly as predicted
//   LEDR_N (red)        fault: the core's sticky double-bit flag
//   LED1   (PMOD2)      solid while the BIST runs, ~1.4 Hz heartbeat once done
module top (
  input  logic CLK,     // 12 MHz
  input  logic BTN_N,   // active-low user button = reset
  output logic LEDR_N,
  output logic LEDG_N,
  output logic LED1
);
  localparam logic [3:0]  ADDR_S = 4'd3, ADDR_D = 4'd5;
  localparam logic [38:0] MASK_S = 39'd1 << 7, MASK_D = (39'd1 << 3) | (39'd1 << 20);

  logic [1:0] rst_sync;
  always_ff @(posedge CLK) rst_sync <= {rst_sync[0], BTN_N};
  wire rst_n = rst_sync[1];

  // Double-bit test runs before the single-bit one: the single's correction
  // writeback lands in the cycle after RD_S, when inject must already be zero.
  typedef enum logic [2:0] {WR, RD, WR_D, RD_D, WR_S, RD_S, DONE} state_t;
  state_t state;
  logic [3:0]  idx;
  logic        fail;
  logic [22:0] hb;

  logic        ack, err_single, err_double, fault;
  logic [31:0] rdata;
  wire         we   = (state == WR || state == WR_D || state == WR_S);
  wire         req  = (state != DONE) && !ack;  // drop req in the ack cycle so the core does not start a second op
  wire [3:0]   addr = (state == WR_S || state == RD_S) ? ADDR_S : (state == WR_D || state == RD_D) ? ADDR_D : idx;
  wire [38:0]  inject = (state == WR_S) ? MASK_S : (state == WR_D) ? MASK_D : '0;

  ecc_mem_ctrl #(.DATA_W(32), .ADDR_W(4), .INJECT(1)) u_ctrl (
    .clk(CLK), .rst_n(rst_n), .req(req), .we(we), .addr(addr), .wdata({8{addr}}),
    .fault_clr(1'b0), .inject(inject), .ack(ack), .rdata(rdata),
    .err_single(err_single), .err_double(err_double), .fault(fault));

  always_ff @(posedge CLK)
    if (!rst_n) begin
      state <= WR; idx <= 0; fail <= 0; hb <= 0;
    end else begin
      hb <= hb + 1;
      case (state)
        WR: if (ack) begin idx <= idx + 1; if (idx == 15) state <= RD; end
        RD: if (ack) begin
          if (rdata != {8{idx}} || err_single || err_double) fail <= 1;
          idx <= idx + 1;
          if (idx == 15) state <= WR_D;
        end
        WR_D: if (ack) state <= RD_D;
        RD_D: if (ack) begin
          if (err_single || !err_double) fail <= 1;
          state <= WR_S;
        end
        WR_S: if (ack) state <= RD_S;
        RD_S: if (ack) begin
          if (rdata != {8{ADDR_S}} || !err_single || err_double) fail <= 1;
          state <= DONE;
        end
        default: ;
      endcase
    end

  assign LEDG_N = ~(state == DONE && !fail);  // on-board LEDs are active low
  assign LEDR_N = ~fault;
  assign LED1   = (state != DONE) | hb[22];   // PMOD2 LEDs are active high
endmodule
