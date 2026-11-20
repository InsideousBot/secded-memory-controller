// Tiny Tapeout wrapper: byte-serial host protocol over the TT pins around ecc_mem_ctrl.
// A byte on ui_in is accepted on each rising edge of STB (uio[0]). First byte of a
// command is {addr[3:0], op[3:0]}; see docs/TT.md for the byte sequences.
module tt_um_ecc_mem_ctrl (
  input  logic [7:0] ui_in,
  output logic [7:0] uo_out,
  input  logic [7:0] uio_in,
  output logic [7:0] uio_out,
  output logic [7:0] uio_oe,
  input  logic       ena,
  input  logic       clk,
  input  logic       rst_n
);
  typedef enum logic [1:0] {IDLE, DATA, MASK, OP} state_t;
  state_t state;

  logic        stb_q, req, we, fault_clr, ack, err_single, err_double, fault, es, ed;
  logic [3:0]  addr;
  logic [2:0]  cnt;
  logic [31:0] wdata, rdata, result;
  logic [39:0] mask;  // 5 bytes shifted in; bits [38:0] are the inject mask

  wire stb = uio_in[0] & ~stb_q;

  ecc_mem_ctrl #(.DATA_W(32), .ADDR_W(4), .INJECT(1)) u_core (
    .clk(clk), .rst_n(rst_n), .req(req), .we(we), .addr(addr), .wdata(wdata),
    .fault_clr(fault_clr), .ack(ack), .rdata(rdata),
    .err_single(err_single), .err_double(err_double), .fault(fault),
    .inject(we ? mask[38:0] : 39'd0));  // host writes only, never the core's own scrub writeback

  assign uo_out  = result[7:0];
  assign uio_oe  = 8'h1E;  // uio[0] STB in; uio[4:1] status out; uio[7:5] unused
  assign uio_out = {3'b0, fault, ed, es, state == OP, 1'b0};
  wire _unused = &{ena, uio_in[7:1], mask[39], 1'b0};

  always_ff @(posedge clk)
    if (!rst_n) begin
      state <= IDLE; stb_q <= 0; req <= 0; we <= 0; fault_clr <= 0;
      mask <= '0; result <= '0; es <= 0; ed <= 0;
    end else begin
      stb_q <= uio_in[0];
      fault_clr <= 0;
      case (state)
        IDLE: if (stb) begin
          addr <= ui_in[7:4]; cnt <= 0;
          case (ui_in[3:0])
            4'h1: state <= DATA;                                   // WRITE: 4 data bytes follow
            4'h2: begin req <= 1; state <= OP; end                 // READ
            4'h3: result <= {result[7:0], result[31:8]};           // NEXT: rotate result byte
            4'h4: fault_clr <= 1;                                  // CLR
            4'h5: state <= MASK;                                   // INJ: 5 mask bytes follow
            default: ;
          endcase
        end
        DATA: if (stb) begin
          wdata <= {ui_in, wdata[31:8]}; cnt <= cnt + 1;
          if (cnt == 3) begin req <= 1; we <= 1; state <= OP; end
        end
        MASK: if (stb) begin
          mask <= {ui_in, mask[39:8]}; cnt <= cnt + 1;
          if (cnt == 4) state <= IDLE;
        end
        default: if (ack) begin  // OP: core finished
          req <= 0; we <= 0; state <= IDLE;
          if (we) mask <= '0;
          else begin result <= rdata; es <= err_single; ed <= err_double; end
        end
      endcase
    end
endmodule
