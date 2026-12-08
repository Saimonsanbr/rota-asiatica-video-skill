#!/usr/bin/env python3
"""Analisa um áudio para achar pausas e energia por janela de tempo.

Uso:
    python3 analyze_audio.py caminho/do/audio.mp3
    python3 analyze_audio.py caminho/do/audio.mp3 --window 0.5

Requer ffmpeg no PATH. Decodifica para 16 kHz mono e calcula RMS.
Valores baixos seguidos indicam pausa. Use junto com silencedetect:

    ffmpeg -i audio.mp3 -af silencedetect=noise=-35dB:d=0.4 -f null -
"""
import argparse
import math
import struct
import subprocess


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--window", type=float, default=0.5)
    ap.add_argument("--rate", type=int, default=16000)
    args = ap.parse_args()

    proc = subprocess.Popen([
        "ffmpeg", "-v", "error",
        "-i", args.audio,
        "-ar", str(args.rate), "-ac", "1",
        "-f", "s16le", "-",
    ], stdout=subprocess.PIPE)
    data = proc.stdout.read()
    proc.wait()
    n = len(data) // 2
    samples = struct.unpack("<" + "h" * n, data)
    win = int(args.rate * args.window)
    for i in range(0, n, win):
        chunk = samples[i:i + win]
        if not chunk:
            continue
        rms = math.sqrt(sum(x * x for x in chunk) / len(chunk))
        t = i / args.rate
        bar = "#" * int(rms / 600)
        print(f"{t:5.2f}s rms={rms:6.0f} {bar}")


if __name__ == "__main__":
    main()
