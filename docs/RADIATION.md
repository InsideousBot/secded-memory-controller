# Radiation campaign: ions on the real layout

Standard ECC testing flips random bits. Ions do not: one strikes a point and deposits charge in every
sensitive node within reach. So the one question SECDED analysis cannot answer by itself is

> how often does **one** ion flip **two** bits of the **same** word in *this* layout?

That event is uncorrectable no matter how fast you scrub. `tb/rad/strike.py` answers it from the
chip's own placement; `tb/rad/test_strikes.py` replays the resulting hit patterns on the RTL.

## Physics, first order

| Step | Relation | Source of the numbers |
|---|---|---|
| Charge deposited along a track | Q [fC] = 10.3 · LET [MeV·cm²/mg] · depth [µm] (silicon, 3.6 eV per pair) | textbook |
| Does a node flip | Q ≥ Q_crit, with Q_crit ≈ 10–20 fC for a 130 nm flop, so LET_th ≈ 1–2 MeV·cm²/mg | published 130 nm data |
| Per-bit cross-section | σ(LET) = σ_sat · (1 − exp(−((LET − L0)/W)^s)), the Weibull fit every radiation test report uses | fit parameters per device |
| Per-bit upset rate | λ_bit = ∫ σ(L) · dΦ(L), with the integral LET spectrum Φ(>L) for the orbit | ESA SPENVIS or CREME96 export (`--spectrum`) |
| Multi-cell upset | every flop whose cell outline lies within radius r of the strike point flips | r = charge-collection radius, swept 0.25–2 µm |

Without a SPENVIS export the script takes λ_bit directly. Default 1e-7 upsets/bit/day is a typical quiet
low-Earth-orbit figure for this class of cell; a solar particle event is modelled as ×1000. **The geometry
findings below do not depend on λ_bit; the absolute rates scale with it.**

## Geometry from the signoff run

`asic/runs/…/final/def/ecc_mem_ctrl.def` names every memory bit's net `mem[a][b]`; the flop driving it
and its placed coordinates come from the same file, its outline from the sky130 LEF. 624 flops,
all `sky130_fd_sc_hd__dfxtp_2`, on a 267 × 277 µm die. `tb/rad/placement.svg` draws them coloured by word.

## Monte Carlo (500,000 strikes per radius, seed 1)

| Radius r | P(any bit hit) | bits per hit | P(≥2 bits of one word \| hit), **as placed** | same, **2-D interleaved** | uncorrectable / day, quiet LEO (as placed) |
|---|---|---|---|---|---|
| 0.25 µm | 0.216 | 1.04 | 5.6e-5 | 0 | 3.3e-9 |
| 0.5 µm | 0.255 | 1.08 | 2.0e-4 | 0 | 1.1e-8 |
| 1 µm | 0.333 | 1.15 | 3.4e-4 | 0 | 1.8e-8 |
| 2 µm | 0.475 | 1.35 | 2.2e-3 | 0 | 1.0e-7 |

Cluster sizes at 1 µm: 141,302 single-bit hits, 24,334 two-bit, 684 three-bit, none larger. Most
multi-bit clusters span *different* words, which SECDED handles as independent singles.

**Finding 1.** The default placer put bits of the same word next to each other often enough that about
one hit in 3,000 at a 1 µm radius is uncorrectable. In quiet orbit that is one event per ~150,000 years
for this 16-word block; scaled to a realistic 64 kB memory it is one every few years, which is why
flight memories interleave.

**Finding 2.** A word-interleaving assignment of the *same* 624 sites (greedy: each site takes the word
whose nearest placed bit is farthest) drives the single-ion double rate to zero at every radius tested.
A naive row-by-row round robin does *not*: it stacks same-word bits in adjacent rows and is worse than
the default at 2 µm. The design action is a placement constraint (OpenROAD region or a
word-interleaved register file), not an RTL change.

## Accumulation between scrubs (the other way to lose a word)

Two independent single upsets in one word before the host re-reads it. Per word r_w = λ_bit · 39;
events/day ≈ 16 · r_w · (r_w · T_scrub).

| Scrub period | Quiet LEO | ×1000 solar event |
|---|---|---|
| 60 s | 1.7e-13 / day | 1.7e-7 / day |

In a storm, accumulation at 60 s exceeds the single-ion term (1.8e-8). To keep it below, scrub every
word at least every ~6 s during an event. That is the number the flight software needs.

## Replay on the RTL (`.venv/bin/pytest -q tb/rad`)

2,000 geometry-derived strikes at r = 1 µm, applied bit-exactly to the DUT memory (several words per
strike when the disc spans them), each affected word then read through the port:

| Outcome | Words |
|---|---|
| corrected (single bit) | 2,332 |
| detected, uncorrectable (two bits of one word) | 1 |
| silent miscorrection | 0 |

Every classification matched the reference code. The one uncorrectable word is the layout finding above,
observed on the DUT.

## Limits

Sensitive volume is approximated by the whole cell outline (real drains are smaller, so absolute
multi-bit rates are conservative). No angular tracks, no charge sharing between rows beyond the disc,
no proton nuclear-reaction modelling, and the cross-section parameters are literature values, not
measurements of this die. All of these change the absolute rates, none change the ranking of
placements.
