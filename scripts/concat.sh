#!/usr/bin/env bash
# 把同一個梗的幾段接成一支：concat.sh 輸出.mp4 第一段.mp4 第二段.mp4 ...
# render.py 產出的編碼參數一致，直接串接不重壓。
set -euo pipefail
out=$1; shift
list=$(mktemp); trap 'rm -f "$list"' EXIT
for f in "$@"; do printf "file '%s'\n" "$(realpath "$f")" >>"$list"; done
ffmpeg -loglevel error -y -f concat -safe 0 -i "$list" -c copy -movflags +faststart "$out"
ffmpeg -loglevel error -y -sseof -1 -i "$out" -frames:v 1 "${out%.mp4}.png"
echo "$out"
