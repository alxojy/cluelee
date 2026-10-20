#!/bin/sh
# Usage: make_clip.sh OUT.wav "Question text"
# Speaks the text with macOS `say`, converts it to 16 kHz mono WAV and prints what Whisper hears.
set -eu
out=$1; text=$2
tmp=$(mktemp -d)
say -v Samantha -r 175 -o "$tmp/q.aiff" "$text"
afconvert -f WAVE -d LEI16@16000 -c 1 "$tmp/q.aiff" "$out"
rm -rf "$tmp"
afinfo "$out" | grep duration
uv run python -c "
import sys, mlx_whisper
r = mlx_whisper.transcribe(sys.argv[1], path_or_hf_repo='mlx-community/whisper-base-mlx')
print('whisper hears:', r['text'].strip())" "$out" 2>&1 | grep -v Fetching | tail -1
