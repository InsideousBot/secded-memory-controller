"""Bit-exact Python model of rtl/ecc_pkg.sv + ecc_enc.sv + ecc_dec.sv."""

DATA_W = 32
P = (DATA_W + (DATA_W - 1).bit_length() + 1 - 1).bit_length()  # $clog2(DATA_W + $clog2(DATA_W) + 1)
WORD_W = DATA_W + P + 1
# Codeword position of data bit k: the k-th non-power-of-two position.
POS = [p for p in range(1, 1 << P) if p & (p - 1)][:DATA_W]


def _parity(x):
    return bin(x).count("1") & 1


def _par(data):
    par = 0
    for k in range(DATA_W):
        if data >> k & 1:
            par ^= POS[k]
    return par


def encode(data):
    """Stored word {ovr, par, data}."""
    par = _par(data)
    ovr = _parity(par) ^ _parity(data)
    return ovr << (DATA_W + P) | par << DATA_W | data


def decode(word):
    """-> (corrected data, single, double); data is meaningless when double."""
    data = word & ((1 << DATA_W) - 1)
    par_in = word >> DATA_W & ((1 << P) - 1)
    syn = _par(data) ^ par_in
    perr = _parity(word)
    if perr and syn in POS:
        data ^= 1 << POS.index(syn)
    return data, perr, int(not perr and syn != 0)


if __name__ == "__main__":
    assert (DATA_W, P, WORD_W) == (32, 6, 39)
    w = encode(0xDEADBEEF)
    assert decode(w) == (0xDEADBEEF, 0, 0)
    assert all(decode(w ^ (1 << b)) == (0xDEADBEEF, 1, 0) for b in range(WORD_W))
    assert decode(w ^ 0b101)[1:] == (0, 1)
    print("ok")
