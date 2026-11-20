// ECC memory controller: SECDED-protected memory with correct-and-writeback.
// Protocol: hold req (and we/addr/wdata) until ack pulses for one cycle.
module ecc_mem_ctrl #(parameter int DATA_W = 32, parameter int ADDR_W = 4,
                      parameter bit INJECT = 0) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              req,
  input  logic              we,
  input  logic [ADDR_W-1:0] addr,
  input  logic [DATA_W-1:0] wdata,
  input  logic              fault_clr,
  input  logic [DATA_W+ecc_pkg::parity_bits(DATA_W):0] inject = '0,  // test hook: XORed into memory writes when INJECT=1
  output logic              ack,
  output logic [DATA_W-1:0] rdata,
  output logic              err_single,  // pulses with ack: corrected
  output logic              err_double,  // pulses with ack: rdata invalid
  output logic              fault        // sticky err_double, cleared by fault_clr
);
  localparam int P = ecc_pkg::parity_bits(DATA_W);
  localparam int W = DATA_W + P + 1;     // {ovr, par, data}

  logic [W-1:0] mem [0:2**ADDR_W-1];

  typedef enum logic [1:0] {IDLE, CHECK, WRITEBACK} state_t;
  state_t state;

  logic [W-1:0]      rd_word;
  logic [ADDR_W-1:0] rd_addr;
  logic [DATA_W-1:0] cor, enc_in;
  logic [P-1:0]      enc_par;
  logic              enc_ovr, single, double;

  assign enc_in = (state == WRITEBACK) ? cor : wdata;
  ecc_enc #(DATA_W) u_enc (.data(enc_in), .par(enc_par), .ovr(enc_ovr));
  ecc_dec #(DATA_W) u_dec (
    .data_in(rd_word[DATA_W-1:0]), .par_in(rd_word[DATA_W +: P]), .ovr_in(rd_word[W-1]),
    .data_out(cor), .single(single), .double(double));

  wire              mem_we   = (state == IDLE && req && we) || state == WRITEBACK;
  wire [ADDR_W-1:0] mem_addr = (state == WRITEBACK) ? rd_addr : addr;
  always_ff @(posedge clk) if (mem_we) mem[mem_addr] <= {enc_ovr, enc_par, enc_in} ^ (INJECT ? inject : '0);

  always_ff @(posedge clk)
    if (!rst_n) begin
      state <= IDLE; ack <= 0; err_single <= 0; err_double <= 0; fault <= 0;
    end else begin
      ack <= 0; err_single <= 0; err_double <= 0;
      if (fault_clr) fault <= 0;
      case (state)
        IDLE: if (req) begin
          if (we) ack <= 1;
          else begin rd_word <= mem[addr]; rd_addr <= addr; state <= CHECK; end
        end
        CHECK: begin
          rdata <= cor; ack <= 1; err_single <= single; err_double <= double;
          if (double) fault <= 1;
          if (single) state <= WRITEBACK; else state <= IDLE;
        end
        default: state <= IDLE;  // WRITEBACK: mem write happens above
      endcase
    end
endmodule
