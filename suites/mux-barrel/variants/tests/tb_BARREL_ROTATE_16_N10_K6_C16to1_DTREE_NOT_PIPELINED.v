// tb_BARREL_ROTATE_16_N10_K6_C16to1_DTREE_NOT_PIPELINED: exhaustive self-check, all 2^16 x 16 (din, sh) pairs, latency 2.
`timescale 1ns/1ps
module tb_BARREL_ROTATE_16_N10_K6_C16to1_DTREE_NOT_PIPELINED;
  reg clk = 0;
  reg [15:0] din = 0;
  reg [3:0] sh = 0;
  wire [15:0] dout;
  BARREL_ROTATE_16_N10_K6_C16to1_DTREE_NOT_PIPELINED dut (.clk(clk), .din(din), .sh(sh), .dout(dout));
  function [15:0] ref_f(input [15:0] a, input [3:0] s);
    reg [31:0] t;
    begin
      t = {16'd0, a};
      t = ((a << s) | (a >> (16 - s)));
      ref_f = t[15:0];
    end
  endfunction
  reg [15:0] hist [0:2];
  integer cyc, errs, i;
  initial begin
    errs = 0;
    for (cyc = 0; cyc < 1048576 + 2; cyc = cyc + 1) begin
      din = cyc[19:4];
      sh = cyc[3:0];
      for (i = 2; i > 0; i = i - 1) hist[i] = hist[i-1];
      hist[0] = ref_f(din, sh);
      #1 clk = 1;
      #1 clk = 0;
      // after this edge dout holds the result of the inputs applied 1 edges earlier,
      // i.e. hist[1] (the value pushed 1 cycles before this one)
      if (cyc >= 1 && dout !== hist[1]) begin
        errs = errs + 1;
        if (errs <= 10) $display("MISMATCH cyc=%0d dout=%h exp=%h", cyc, dout, hist[1]);
      end
    end
    if (errs == 0) $display("PASS BARREL_ROTATE_16_N10_K6_C16to1_DTREE_NOT_PIPELINED %0d checks", 1048576 + 1);
    else $display("FAIL BARREL_ROTATE_16_N10_K6_C16to1_DTREE_NOT_PIPELINED errors=%0d", errs);
    $finish;
  end
endmodule
