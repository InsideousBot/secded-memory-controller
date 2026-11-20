// Formal proof of the SECDED code: for ALL data and ALL error masks.
// Proved combinationally by Yosys `sat -prove-asserts` (no simulation, no sampling).
module ecc_code_formal #(parameter int DATA_W = 32) (
  input logic [DATA_W-1:0]                       data,
  input logic [DATA_W+ecc_pkg::parity_bits(DATA_W):0] err
);
  localparam int P = ecc_pkg::parity_bits(DATA_W);
  localparam int W = DATA_W + P + 1;

  logic [P-1:0] par; logic ovr;
  ecc_enc #(DATA_W) u_enc (.data(data), .par(par), .ovr(ovr));
  wire [W-1:0] word = {ovr, par, data} ^ err;
  logic [DATA_W-1:0] dout; logic single, double;
  ecc_dec #(DATA_W) u_dec (.data_in(word[DATA_W-1:0]), .par_in(word[DATA_W +: P]), .ovr_in(word[W-1]),
                           .data_out(dout), .single(single), .double(double));

  integer n;
  always_comb begin
    n = 0;
    for (int i = 0; i < W; i++) n = n + err[i];
    if (n == 0) assert (dout == data && !single && !double);   // clean word passes untouched
    if (n == 1) assert (dout == data && single && !double);    // every single flip corrected
    if (n == 2) assert (!single && double);                    // every double flip detected
    if (n % 2 == 1) assert (single);                           // odd flips never look clean
    assert (!(single && double));
  end
endmodule
