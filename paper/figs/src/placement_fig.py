"""Print version of the memory-flop placement map. Writes placement.svg next to this file."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tb/rad"))
from strike import parse_placement, BITS, WORDS  # noqa: E402

PAL = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
       "#bcbd22", "#17becf", "#393b79", "#637939", "#8c6d31", "#843c39", "#7b4173", "#3182bd"]
rects, (dw, dh) = parse_placement()
sc = 3.0
W, H = dw * sc, dh * sc
leg_w = 70.0          # legend column on the right, svg units
pad = 14.0
out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W+leg_w+2*pad:.0f} {H+2*pad+28:.0f}" '
       f'font-family="Helvetica, Arial, sans-serif" font-size="11">',
       '<rect width="100%" height="100%" fill="white"/>',
       f'<g transform="translate({pad},{pad})">',
       f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#f4f4f4" stroke="#333" stroke-width="1"/>']
for i, (x0, y0, x1, y1) in enumerate(rects):
    out.append(f'<rect x="{x0*sc:.1f}" y="{(dh-y1)*sc:.1f}" width="{(x1-x0)*sc:.1f}" height="{(y1-y0)*sc:.1f}" '
               f'fill="{PAL[i // BITS]}" stroke="#222" stroke-width="0.3"/>')
# scale bar: 50 um
bar = 50 * sc
out.append(f'<line x1="{W-bar-8:.1f}" y1="{H+16:.1f}" x2="{W-8:.1f}" y2="{H+16:.1f}" stroke="#000" stroke-width="2"/>')
out.append(f'<text x="{W-bar/2-8:.1f}" y="{H+28:.1f}" text-anchor="middle">50 µm</text>')
out.append(f'<text x="0" y="{H+28:.1f}">die {dw:.0f} × {dh:.0f} µm, 624 memory flip-flops</text>')
# legend
lx = W + 18
out.append(f'<text x="{lx:.1f}" y="10" font-weight="bold">word</text>')
for w in range(WORDS):
    y = 22 + w * 16
    out.append(f'<rect x="{lx:.1f}" y="{y-9:.1f}" width="14" height="10" fill="{PAL[w]}" stroke="#222" stroke-width="0.3"/>')
    out.append(f'<text x="{lx+19:.1f}" y="{y:.1f}">{w}</text>')
out += ['</g>', '</svg>']
(HERE / "placement.svg").write_text("\n".join(out))
print("ok", int(W), int(H))
