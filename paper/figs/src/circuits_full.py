"""Emit TikZ for the complete SECDED encoder and decoder, derived from
rtl/ecc_pkg.sv::data_pos so the drawings match the hardware bit for bit."""
from pathlib import Path

W, P = 32, 6


def data_pos(k, nbits=P):  # mirrors ecc_pkg::data_pos
    n = 0
    for pos in range(1, 1 << nbits):
        if pos & (pos - 1):
            if n == k:
                return pos
            n += 1


POS = [data_pos(k) for k in range(W)]
TAPS = [[k for k in range(W) if POS[k] >> j & 1] for j in range(P)]


def r(v):
    return round(v, 2)


def xor_sym(o, x, y, label, w=3.2, h=1.3):
    x, y = r(x), r(y)
    """Hand-drawn XOR symbol (any fan-in) with back at x, tip at x+w, output label."""
    o.append(f"\\draw ({x},{y+h}) .. controls ({x+.6},{y+.5*h}) and ({x+.6},{y-.5*h}) .. ({x},{y-h});")
    o.append(f"\\draw ({x+.5},{y+h}) .. controls ({x+1.1},{y+.5*h}) and ({x+1.1},{y-.5*h}) .. ({x+.5},{y-h})"
             f" .. controls ({x+2.0},{y-h}) and ({x+w-.4},{y-.5*h}) .. ({x+w},{y})"
             f" .. controls ({x+w-.4},{y+.5*h}) and ({x+2.0},{y+h}) .. ({x+.5},{y+h});")
    o.append(f"\\draw ({x+w},{y}) -- ({x+w+1.4},{y}) node[right,inner sep=1pt] {{{label}}};")
    return x + w + 1.4


def encoder():
    px, py = 2.1, 3.6
    xs = {k: (W - 1 - k) * px for k in range(W)}          # d31 leftmost
    ys = [-(j + 1) * py for j in range(P)]
    yov = -(P + 1) * py - 1.0
    o = [r"\begin{tikzpicture}[x=1mm,y=1mm,font=\tiny,line cap=round]"]
    for k, x in xs.items():
        o.append(f"\\draw ({x},0.6) -- ({x},{yov-1.2});")
        o.append(f"\\node[rotate=90,anchor=west,inner sep=0] at ({x},1.0) {{$d_{{{k}}}$}};")
    xgb = xs[0] + 2.6
    xout = xgb + 3.2 + 1.4
    for j, y in enumerate(ys):
        o.append(f"\\draw (-1.5,{y}) -- ({xgb+0.4},{y});")
        for k in TAPS[j]:
            o.append(f"\\fill ({xs[k]},{y}) circle (0.45);")
        xdrop = xout + 0.9 * (P - 1 - j)
        xor_sym(o, xgb, y, "")
        o.append(f"\\draw ({xout},{y}) -- ({xdrop},{y}) -- ({xdrop},{yov});")
        o.append(f"\\fill ({xdrop},{yov}) circle (0.45);")
        o.append(f"\\node[above,inner sep=1pt] at ({xdrop},{y}) {{$P_{{{j}}}$}};")
    xgb2 = xout + 0.9 * (P - 1) + 2.6
    o.append(f"\\draw (-1.5,{yov}) -- ({xgb2+0.4},{yov});")
    for k in range(W):
        o.append(f"\\fill ({xs[k]},{yov}) circle (0.45);")
    xor_sym(o, xgb2, yov, r"$\mathrm{ov}$")
    fan = ", ".join(f"$P_{j}$ {len(TAPS[j])}" for j in range(P)) + f", ov {W+P}"
    o.append(f"\\node[anchor=north west,align=left,text width={xgb2+6:.0f}mm,inner sep=0] at (-1.5,{yov-2.6}) "
             f"{{$\\bullet$ = input to that row's XOR tree; row $j$ taps every $d_k$ with bit $j$ of $\\mathrm{{POS}}(k)$ set. "
             f"Fan-in: {fan}.}};")
    o.append(r"\end{tikzpicture}")
    return "\n".join(o)


def decoder():
    o = [r"\begin{tikzpicture}[x=1mm,y=1mm,font=\tiny,line cap=round,circuit logic US,circuit symbol unit=3.6pt,",
         r"  every circuit symbol/.style={logic gate input sep=1.1mm},>={Latex[length=1.2mm]},",
         r"  blk/.style={draw,rounded corners=1pt,align=center,inner sep=2pt},dot/.style={circle,fill,inner sep=0,minimum size=0.9mm}]"]
    # --- syndrome: recompute P', xor with stored P ---
    o.append(r"\node[blk,minimum width=18mm,minimum height=24mm] (enc) at (15,-13) {recompute\\$P'_{5:0}$\\(same tap\\network as\\the encoder)};")
    o.append(r"\draw[->] (0,-13) node[left] {$d_{31:0}$} -- (enc.west);")
    xb, xs_bus = 32, 50
    for j in range(P):
        y = -2 - 4.4 * j
        o.append(f"\\node[xor gate,inputs=nn,anchor=input 1] (sx{j}) at (40,{y}) {{}};")
        o.append(f"\\draw (enc.east |- sx{j}.input 1) -- (sx{j}.input 1) node[pos=0.25,above,inner sep=1pt] {{$P'_{j}$}};")
        o.append(f"\\draw ({xb},0 |- sx{j}.input 2) -- (sx{j}.input 2) node[pos=0.5,below,inner sep=1pt] {{$P_{j}$}};")
        o.append(f"\\node[dot] at ({xb},0 |- sx{j}.input 2) {{}};")
        o.append(f"\\draw (sx{j}.output) -- ({xs_bus},{y}) node[pos=0.35,above,inner sep=1pt] {{$s_{j}$}};")
        o.append(f"\\node[dot] at ({xs_bus},{y}) {{}};")
    o.append(f"\\draw (0,-27.5) node[left,align=right] {{$P_{{5:0}}$\\\\(stored)}} -- ({xb},-27.5) -- ({xb},0 |- sx0.input 2);")
    ys = -34
    o.append(f"\\draw[very thick] ({xs_bus},-2) -- ({xs_bus},{ys}) -- (178,{ys});")
    o.append(f"\\node[left,inner sep=1pt] at ({xs_bus},-26.5) {{$s_{{5:0}}$}};")
    # --- flags ---
    o.append(r"\node[or gate,inputs=nnnnnn,anchor=west] (orz) at (58,-10) {};")
    for i in range(1, 7):
        o.append(f"\\draw ({xs_bus},0 |- orz.input {i}) -- (orz.input {i});")
        o.append(f"\\node[dot] at ({xs_bus},0 |- orz.input {i}) {{}};")
    o.append(r"\node[and gate,inputs=nn,anchor=input 1] (dbl) at (92,-10) {};")
    o.append(r"\draw (orz.output) -- (dbl.input 1) node[pos=0.5,above,inner sep=1pt] {$s\neq 0$};")
    o.append(r"\node[not gate,anchor=output] (nt) at (dbl.input 2) {};")
    o.append(r"\draw[->] (dbl.output) -- ++(3,0) node[right] {\texttt{double}};")
    # --- overall parity e ---
    ye = -27.5
    o.append(f"\\draw (70,{ye}) -- (77,{ye});")
    o.append(f"\\node[above,inner sep=1pt,anchor=south west] at (53,{ye}) {{$\\{{\\mathrm{{ov}},P_{{5:0}},d_{{31:0}}\\}}$}};")
    o.append(f"\\draw (73,{ye+0.7}) -- (74,{ye-0.7});")
    xe = xor_sym(o, 77, ye, "")
    yeb = -40.5
    o.append(f"\\draw ({xe},{ye}) -- (178,{ye}) -- (178,{yeb}) -- (1,{yeb}) node[left,inner sep=1pt] {{$e$}};")
    o.append(f"\\node[dot] at ({xe+2},{ye}) {{}};")
    o.append(f"\\draw ({xe+2},{ye}) |- (nt.input);")
    o.append(f"\\node[above,inner sep=1pt,anchor=south west] at ({xe+4},{ye}) {{$e$ = parity of all 39 stored bits (1: odd number of flipped bits); \\texttt{{single}} $=e$}};")
    # --- 32 correction slices ---
    pitch, x0 = 5.4, 6.4
    for k in range(W):
        xc = r(x0 + k * pitch)
        o.append(f"\\node[blk,minimum width=3.2mm,minimum height=2.8mm,inner sep=1pt] (c{k}) at ({xc},-37) {{${POS[k]}$}};")
        o.append(f"\\draw (c{k}.north) -- ({xc},{ys});  \\node[dot] at ({xc},{ys}) {{}};")
        o.append(f"\\node[and gate,inputs=nn,point down,anchor=input 1] (a{k}) at ({xc},-43) {{}};")
        o.append(f"\\draw (c{k}.south) -- (a{k}.input 1);")
        o.append(f"\\draw (a{k}.input 2) -- (a{k}.input 2 |- 0,{yeb});  \\node[dot] at (a{k}.input 2 |- 0,{yeb}) {{}};")
        o.append(f"\\node[xor gate,inputs=nn,point down,anchor=input 1] (x{k}) at ($(a{k}.output)+(0,-2.6)$) {{}};")
        o.append(f"\\draw (a{k}.output) -- (x{k}.input 1);")
        o.append(f"\\draw (x{k}.input 2) -- ++(0,0.6) -| ({xc-2.4},-31.5) node[above,inner sep=1pt] {{$d_{{{k}}}$}};")
        o.append(f"\\draw[->] (x{k}.output) -- ++(0,-1.6) node[below,inner sep=1pt] {{$d'_{{{k}}}$}};")
    o.append(r"\node[anchor=north west,inner sep=0] at (0,-60.5) {One slice per data bit $k$ (all 32 shown). Box: $\mathrm{POS}(k)$, the codeword position of $d_k$; the slice flips $d_k$ only when $s=\mathrm{POS}(k)$ and $e=1$. A syndrome at a check-bit position (1, 2, 4, 8, 16, 32) matches no slice. $d'_k$: corrected data bit.};")
    o.append(r"\end{tikzpicture}")
    return "\n".join(o)


here = Path(__file__).parent
(here / "enc_full.tex").write_text(encoder() + "\n")
(here / "dec_full.tex").write_text(decoder() + "\n")
print("POS =", POS)
print("fan-in =", [len(t) for t in TAPS])
