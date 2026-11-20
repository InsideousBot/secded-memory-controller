<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

A 16-word x 32-bit memory protected by a Hamming(39,32) SECDED code. Every write stores
32 data bits, 6 Hamming check bits and 1 overall-parity bit. Every read decodes the stored
word: a single flipped bit (data or check) is corrected on the way out and the corrected
word is written back (scrub-on-read); two flipped bits raise `ERR_DOUBLE` and set a sticky
`FAULT` flag. Since nothing on a shuttle chip flips bits on demand, a 39-bit inject mask
register is XORed into the stored word of the next write so the correction and detection
can be demonstrated on real silicon.

The host talks to it byte-serially: a byte on `DIN[7:0]` is accepted on every rising edge
of `STB`. The first byte of a command is `{addr[3:0], op[3:0]}`:

| op | name | bytes after the command byte | effect |
|---|---|---|---|
| 1 | WRITE | 4 data bytes, LSB first | stores the word (XOR inject mask, then clears the mask) |
| 2 | READ | none | decodes `addr`; `DOUT` shows data byte 0, flags on `uio[3:2]` |
| 3 | NEXT | none | rotates the read result by one byte onto `DOUT` |
| 4 | CLR | none | clears `FAULT` |
| 5 | INJ | 5 mask bytes, LSB first (39 bits used) | loads the inject mask |

`BUSY` is high while the memory core is working (2 clocks for a write, 3 for a read);
bytes sent while `BUSY` is high are ignored. `ERR_SINGLE`/`ERR_DOUBLE` hold the flags of
the last read; `FAULT` is sticky until `CLR`.

## How to test

Clock at up to 50 MHz, hold `rst_n` low for two clocks, drive `STB` low. Then, with any
microcontroller GPIO (each byte: put it on `DIN`, raise `STB`, lower `STB`):

1. `0x31 0xEF 0xBE 0xAD 0xDE` writes `0xDEADBEEF` to address 3.
2. `0x32` reads it: `DOUT` = `0xEF`; `0x03`, `0x03`, `0x03` step `DOUT` through `0xBE`,
   `0xAD`, `0xDE`. `ERR_SINGLE` = `ERR_DOUBLE` = 0.
3. `0x05 0x80 0x00 0x00 0x00 0x00` arms a flip of stored bit 7, then repeat step 1.
   Reading address 3 now gives `0xDEADBEEF` again with `ERR_SINGLE` = 1; reading it once
   more gives `ERR_SINGLE` = 0 because the first read scrubbed the word.
4. `0x05 0x08 0x00 0x10 0x00 0x00` arms a double flip (bits 3 and 20), write again, read:
   `ERR_DOUBLE` = 1 and `FAULT` stays 1 until `0x04`.

Bit positions 0-31 of the mask are data bits, 32-37 the check bits, 38 the overall parity.

## External hardware

None. Any GPIO-capable microcontroller (the RP2040 on the Tiny Tapeout demo board works)
to drive `DIN`/`STB` and read `DOUT` and the status pins.
