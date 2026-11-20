"""Orbit-and-geometry single-event upset campaign for ecc_mem_ctrl.

Instead of flipping random bits, model what an ion does: it lands at a point on the die and
deposits charge in every sensitive node within a collection radius. Using the chip's own
post-layout placement (DEF) this answers a question SECDED analysis alone cannot:

    how often does ONE ion flip TWO bits of the SAME word (uncorrectable) in this layout?

Physics, first order (see docs/RADIATION.md):
  deposited charge   Q(fC) = 10.3 * LET(MeV cm2/mg) * depth(um)        (silicon, 3.6 eV/pair)
  a node flips if    Q >= Qcrit                                          (Qcrit ~ 10-20 fC at 130 nm)
  cross-section      sigma(LET) = sig_sat * (1 - exp(-((LET-L0)/W)^s))   (Weibull fit)
  per-bit rate       lambda_bit = integral sigma(L) dPhi(L)              (Phi from SPENVIS / CREME96)
  multi-cell upset   every flop whose cell outline is within radius r of the strike point flips

Usage:
  strike.py [--strikes N] [--radii 0.25,0.5,1,2] [--lambda-bit 1e-7] [--scrub-s 60]
            [--spectrum csv --sig-sat 1e-8 --l0 1 --w 20 --s 1.5]
Outputs results.json, strikes.json (replayable hit patterns), placement.svg next to this file.
"""
import argparse, glob, json, math, re
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEF = ROOT / "asic/runs/RUN_2026-11-20_06-02-30/final/def/ecc_mem_ctrl.def"
LEF = glob.glob(str(Path.home() / ".ciel/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lef/sky130_fd_sc_hd.lef"))[0]
WORDS, BITS = 16, 39


def parse_placement():
    """-> rects[624, 4] (x0, y0, x1, y1) in um ordered (word, bit); die (w, h) um."""
    txt = DEF.read_text()
    unit = int(re.search(r"UNITS DISTANCE MICRONS (\d+)", txt).group(1))
    dw, dh = (int(v) / unit for v in re.search(r"DIEAREA \( 0 0 \) \( (\d+) (\d+) \)", txt).groups())
    comps = {m[0]: (m[1], int(m[2]) / unit, int(m[3]) / unit)
             for m in re.findall(r"- (\S+) (sky130_fd_sc_hd__\S+) \+ PLACED \( (\d+) (\d+) \)", txt)}
    sizes = {m[0]: (float(m[1]), float(m[2]))
             for m in re.findall(r"MACRO (\S+)\n(?:(?!END MACRO).)*?SIZE ([\d.]+) BY ([\d.]+)", open(LEF).read(), re.S)}
    rects = np.zeros((WORDS * BITS, 4))
    for a, b, pins in re.findall(r"- mem\\\[(\d+)\\\]\\\[(\d+)\\\] (.*?) \+ USE SIGNAL", txt, re.S):
        inst = re.search(r"\( (\S+) Q \)", pins).group(1)   # the flop driving net mem[a][b]
        cell, x, y = comps[inst]
        w, h = sizes[cell]
        rects[int(a) * BITS + int(b)] = (x, y, x + w, y + h)
    assert (rects[:, 2] > 0).all(), "some memory bit has no placed flop"
    return rects, (dw, dh)


def strike_stats(rects, die, radius, n, rng, keep=0):
    """Monte Carlo: n uniform strike points, disc radius r. Returns metrics and optional hit patterns."""
    hit_any = bits_total = multi_word = triple_word = 0
    cluster = np.zeros(8, dtype=np.int64)  # histogram of bits flipped per hitting strike (capped)
    patterns = []
    x0, y0, x1, y1 = rects.T
    for start in range(0, n, 50_000):
        m = min(50_000, n - start)
        px = rng.uniform(0, die[0], m)[:, None]
        py = rng.uniform(0, die[1], m)[:, None]
        dx = np.maximum(np.maximum(x0 - px, px - x1), 0)
        dy = np.maximum(np.maximum(y0 - py, py - y1), 0)
        hits = dx * dx + dy * dy <= radius * radius            # (m, 624)
        nb = hits.sum(1)
        h = nb > 0
        per_word = hits[h].reshape(-1, WORDS, BITS).sum(2)      # (hits, 16)
        hit_any += int(h.sum()); bits_total += int(nb.sum())
        multi_word += int((per_word >= 2).any(1).sum())
        triple_word += int((per_word >= 3).any(1).sum())
        np.add.at(cluster, np.minimum(nb[h], 7), 1)
        if keep and len(patterns) < keep:
            for row in hits[h][: keep - len(patterns)]:
                words = {}
                for idx in np.nonzero(row)[0]:
                    words.setdefault(int(idx // BITS), 0)
                    words[int(idx // BITS)] |= 1 << int(idx % BITS)
                patterns.append(words)
    return {
        "radius_um": radius,
        "p_hit": hit_any / n,
        "bits_per_hit": bits_total / max(hit_any, 1),
        "p_same_word_2plus_given_hit": multi_word / max(hit_any, 1),
        "p_same_word_3plus_given_hit": triple_word / max(hit_any, 1),
        "cluster_hist": {str(k if k < 7 else "7+"): int(v) for k, v in enumerate(cluster) if k},
    }, patterns


def interleave(rects):
    """Same 624 physical sites, bits re-assigned greedily: each site takes the word whose nearest
    already-placed bit is farthest away (2-D aware; a row-wise round robin stacks words vertically).
    This is what a word-interleaving placement constraint would buy."""
    cx, cy = (rects[:, 0] + rects[:, 2]) / 2, (rects[:, 1] + rects[:, 3]) / 2
    order = np.lexsort((cx, np.round(cy, 2)))
    placed = [[] for _ in range(WORDS)]
    out = np.zeros_like(rects)
    for site in order:
        best, bestd = None, -1.0
        for w in range(WORDS):
            if len(placed[w]) == BITS:
                continue
            d = min((np.hypot(cx[site] - cx[q], cy[site] - cy[q]) for q in placed[w]), default=1e9)
            if d > bestd:
                best, bestd = w, d
        out[best * BITS + len(placed[best])] = rects[site]
        placed[best].append(site)
    return out


def weibull_rate(csv, sig_sat, l0, w, s):
    """lambda_bit from an integral LET spectrum (LET, Phi(>LET) per cm2 per day), SPENVIS/CREME96 style."""
    pts = np.loadtxt(csv, delimiter=",", skiprows=1)
    let, phi = pts[:, 0], pts[:, 1]
    sig = np.where(let > l0, sig_sat * (1 - np.exp(-(((let - l0) / w) ** s))), 0.0)
    return float(np.sum(0.5 * (sig[1:] + sig[:-1]) * -(np.diff(phi))))


def svg(rects, die, path):
    pal = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f",
           "#bcbd22", "#17becf", "#393b79", "#637939", "#8c6d31", "#843c39", "#7b4173", "#3182bd"]
    sc = 3.0
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {die[0]*sc:.0f} {die[1]*sc:.0f}" width="{die[0]*sc:.0f}" height="{die[1]*sc:.0f}">',
           f'<rect width="100%" height="100%" fill="#101216"/>']
    for i, (x0, y0, x1, y1) in enumerate(rects):
        out.append(f'<rect x="{x0*sc:.1f}" y="{(die[1]-y1)*sc:.1f}" width="{(x1-x0)*sc:.1f}" height="{(y1-y0)*sc:.1f}" fill="{pal[i // BITS]}"><title>word {i // BITS} bit {i % BITS}</title></rect>')
    out.append("</svg>")
    Path(path).write_text("\n".join(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strikes", type=int, default=2_000_000)
    ap.add_argument("--radii", default="0.25,0.5,1,2")
    ap.add_argument("--lambda-bit", type=float, default=1e-7, help="upsets / bit / day (quiet LEO default)")
    ap.add_argument("--spe-factor", type=float, default=1000, help="rate multiplier during a solar particle event")
    ap.add_argument("--scrub-s", type=float, default=60, help="host reads every word this often (s)")
    ap.add_argument("--spectrum", help="CSV: LET, integral flux per cm2 per day")
    ap.add_argument("--sig-sat", type=float, default=1e-8); ap.add_argument("--l0", type=float, default=1.0)
    ap.add_argument("--w", type=float, default=20.0); ap.add_argument("--s", type=float, default=1.5)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    rects, die = parse_placement()
    lam = weibull_rate(a.spectrum, a.sig_sat, a.l0, a.w, a.s) if a.spectrum else a.lambda_bit
    nbits = WORDS * BITS
    print(f"placement: {nbits} memory flops on a {die[0]:.0f} x {die[1]:.0f} um die; lambda_bit = {lam:.2e} /bit/day")
    print(f"charge: LET 1 MeV cm2/mg over 1 um = 10.3 fC; Qcrit 15 fC -> LET threshold {15/10.3:.1f} MeV cm2/mg")

    res = {"die_um": die, "lambda_bit_per_day": lam, "scrub_s": a.scrub_s, "radii": []}
    strikes_json = None
    for r in [float(v) for v in a.radii.split(",")]:
        act, pats = strike_stats(rects, die, r, a.strikes, rng, keep=2000 if r == 1.0 else 0)
        il, _ = strike_stats(interleave(rects), die, r, a.strikes, rng)
        if pats:
            strikes_json = pats
        # rate bookkeeping: lambda_bit*nbits bit-upsets/day = strikes_hitting/day * bits_per_hit
        hits_per_day = lam * nbits / act["bits_per_hit"]
        row = {**act,
               "uncorrectable_per_day_single_ion": hits_per_day * act["p_same_word_2plus_given_hit"],
               "uncorrectable_per_day_single_ion_interleaved": lam * nbits / il["bits_per_hit"] * il["p_same_word_2plus_given_hit"],
               "interleaved": il}
        res["radii"].append(row)
        print(f"r={r:4.2f} um  P(hit)={act['p_hit']:.3e}  bits/hit={act['bits_per_hit']:.2f}  "
              f"P(2+ same word|hit)={act['p_same_word_2plus_given_hit']:.3e}  (interleaved {il['p_same_word_2plus_given_hit']:.3e})  "
              f"uncorrectable/day={row['uncorrectable_per_day_single_ion']:.2e}  cluster={act['cluster_hist']}")

    # accumulation between scrubs (two independent single upsets in one word before it is re-read):
    # per-word rate rw = lambda*39; P(second hit within T) ~ rw*T; events/day = 16 * rw * (rw*T_days)
    t_days = a.scrub_s / 86400
    rw = lam * BITS
    res["uncorrectable_per_day_accumulation"] = WORDS * rw * rw * t_days
    res["uncorrectable_per_day_accumulation_spe"] = WORDS * (rw * a.spe_factor) ** 2 * t_days
    print(f"accumulation with scrub every {a.scrub_s:.0f} s: {res['uncorrectable_per_day_accumulation']:.2e} /day quiet, "
          f"{res['uncorrectable_per_day_accumulation_spe']:.2e} /day during a x{a.spe_factor:.0f} solar event")

    (HERE / "results.json").write_text(json.dumps(res, indent=1))
    if strikes_json:
        (HERE / "strikes.json").write_text(json.dumps([{str(k): v for k, v in p.items()} for p in strikes_json]))
    svg(rects, die, HERE / "placement.svg")


if __name__ == "__main__":
    main()
