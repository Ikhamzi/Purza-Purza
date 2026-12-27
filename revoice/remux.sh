#!/bin/bash
# remux.sh EP_FOLDER VIDEO.mp4 OUT.mp4 — swap in voice_ov.wav, same 1.15x speed + loudness as the original
ep=$1; total=$(python3 -c "import json;print(json.load(open('$ep/timings.json'))['total'])")
ffmpeg -y -v error -i "$2" -i "$ep/voice_ov.wav" -filter_complex "[1:a]apad=whole_dur=$total,atempo=1.15,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]" -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart "$3"
