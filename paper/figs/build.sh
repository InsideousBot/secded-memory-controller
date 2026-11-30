#!/bin/sh
# Rebuild every drawn figure of the paper as a vector PDF (Times text to match IEEEtran).
# Usage: sh paper/figs/build.sh      Needs: tectonic, rsvg-convert, python3 (+numpy), sips (macOS).
set -e
cd "$(dirname "$0")"
B=$(mktemp -d)
hdr='\documentclass[border=5pt]{standalone}
\usepackage{times}
\usepackage{amsmath,amssymb}
\usepackage{tikz}
\usetikzlibrary{arrows.meta,positioning,fit,calc,circuits.logic.US}
\input{circuits.tex}
\begin{document}'
mk() { cp circuits.tex hmatrix.tex src/*.tex "$B/"; printf '%s\n%s\n\\end{document}\n' "$hdr" "$2" > "$B/doc_$1.tex"
       (cd "$B" && tectonic -X compile "doc_$1.tex") >/dev/null 2>"$B/doc_$1.log" || { cat "$B/doc_$1.log"; exit 1; }
       mv "$B/doc_$1.pdf" "$1.pdf"; echo "ok $1.pdf"; }
mk block     '\input{block.tex}'
mk hmatrix  '\input{hmatrix.tex}'
python3 src/circuits_full.py >/dev/null
mk enc_full '\input{enc_full.tex}'
mk dec_full '\input{dec_full.tex}'
mk fsm       '\figFsm'
python3 src/placement_fig.py && rsvg-convert -f pdf -o placement.pdf src/placement.svg && echo "ok placement.pdf"
# die render: trim the grey margin around the core (source is 1800 px, die spans ~70..1735)
cp die.jpg "$B/die.jpg"; sips -c 1670 1670 --cropOffset 65 65 "$B/die.jpg" --out die_crop.jpg >/dev/null && echo "ok die_crop.jpg"

rm -rf "$B"
