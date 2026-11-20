// SECDED decode: corrects one flipped bit, flags two.
module ecc_dec #(parameter int DATA_W = 32) (
  input  logic [DATA_W-1:0]                       data_in,
  input  logic [ecc_pkg::parity_bits(DATA_W)-1:0] par_in,
  input  logic                                    ovr_in,
  output logic [DATA_W-1:0]                       data_out,
  output logic                                    single,
  output logic                                    double
);
  localparam int P = ecc_pkg::parity_bits(DATA_W);

  logic [P-1:0] par_calc, syn;
  ecc_enc #(DATA_W) u_enc (.data(data_in), .par(par_calc), .ovr());

  assign syn    = par_calc ^ par_in;
  wire   perr   = ^{ovr_in, par_in, data_in};  // odd number of flipped bits
  assign single = perr;
  assign double = ~perr & |syn;

  for (genvar k = 0; k < DATA_W; k++) begin : g_fix
    localparam int POS = ecc_pkg::data_pos(k, P);
    assign data_out[k] = data_in[k] ^ (perr && syn == POS[P-1:0]);
  end
endmodule
