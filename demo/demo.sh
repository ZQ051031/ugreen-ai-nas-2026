#!/usr/bin/env bash
set -eu

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
source="$work/源素材"
delivery="$work/交付"
mkdir -p -- "$source" "$delivery"

python3 - "$source" "$work" <<'PY'
from pathlib import Path
import struct
import sys
import wave

project, work = map(Path, sys.argv[1:])

def write_wave(path, level):
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        audio.writeframes(b"".join(struct.pack("<h", level if i % 20 < 10 else -level)
                                   for i in range(8000)))

write_wave(project / "配音.wav", 1500)
write_wave(work / "wrong-take.wav", 2400)
(project / "剪辑说明.txt").write_text("Media handoff development demo.\n", encoding="utf-8")
(project / "字幕.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\n开场\n", encoding="utf-8")
PY

cp -R -- "$source"/. "$delivery"/
rm -- "$delivery/字幕.srt"
cp -- "$work/wrong-take.wav" "$delivery/配音.wav"

printf '%s\n' 'Local development demo only. Final testing requires real project assets on UGREEN NAS.'
status=0
python3 "$repo/preflight.py" "$source" "$delivery" --format both || status=$?
if [ "$status" -ne 1 ]; then
    printf 'Expected differences (exit 1), got exit %s\n' "$status" >&2
    exit 1
fi
