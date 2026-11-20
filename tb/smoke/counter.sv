module counter(input logic clk, input logic rst_n, output logic [7:0] count);
  always_ff @(posedge clk) count <= rst_n ? count + 1 : 8'd0;
endmodule
