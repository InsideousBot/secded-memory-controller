package ecc_pkg;
  // Hamming check bits for a data width. Closed form holds for widths 8..128
  // (smallest p with 2**p >= data_w + p + 1).
  function automatic int parity_bits(input int data_w);
    parity_bits = $clog2(data_w + $clog2(data_w) + 1);
  endfunction

  // Codeword position (1-based) of data bit k. Powers of two hold check bits.
  function automatic int data_pos(input int k, input int nbits);
    integer n, pos;  // plain Verilog style: Yosys constant functions reject int-with-initializer
    begin
      n = 0; data_pos = 0;
      for (pos = 1; pos < (1 << nbits); pos = pos + 1)
        if ((pos & (pos - 1)) != 0) begin
          if (n == k && data_pos == 0) data_pos = pos;
          n = n + 1;
        end
    end
  endfunction
endpackage
