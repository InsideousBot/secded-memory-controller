// Hamming check bits + overall parity for SECDED.
module ecc_enc #(parameter int DATA_W = 32) (
  input  logic [DATA_W-1:0]                     data,
  output logic [ecc_pkg::parity_bits(DATA_W)-1:0] par,
  output logic                                  ovr
);
  localparam int P = ecc_pkg::parity_bits(DATA_W);

  logic [DATA_W-1:0][P-1:0] term;
  for (genvar k = 0; k < DATA_W; k++) begin : g_pos
    localparam int POS = ecc_pkg::data_pos(k, P);
    assign term[k] = data[k] ? POS[P-1:0] : '0;
  end

  always_comb begin
    par = '0;
    for (int k = 0; k < DATA_W; k++) par ^= term[k];
  end
  assign ovr = ^{par, data};
endmodule
