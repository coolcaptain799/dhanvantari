#!/usr/bin/env bash
# Rebuild the animated ADME film — v3: real frame-by-frame animation.
# Renders ~3,100 animated frames (travelling pill, dissolving particles,
# blood-flow streams, receptor docking, rising bladder pool, animated title
# cards + subtitle cues) over the 3D-medical scene renders, assembles the
# voice-over narration track and muxes video/adme-journey.mp4.
#
# Usage:  bash scripts/assemble-film.sh [--probe]
# Needs:  tools/ffmpeg + tools/ffprobe (bundled static build), python3, PIL, numpy
set -e
cd "$(dirname "$0")/.."
python3 scripts/render_film.py "$@"
