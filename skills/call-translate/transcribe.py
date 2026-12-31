"""Transcribe a phone-call recording (Arabic / Egyptian dialect, possibly mixed with other languages).

Usage:
    python transcribe.py <audio_file> [--model large-v3] [--out <dir>]

Run with env: PYTHONIOENCODING=utf-8 KMP_DUPLICATE_LIB_OK=TRUE

Steps:
  1. ffmpeg -> 16 kHz mono WAV (bypasses PyAV, which breaks with faster-whisper 1.2.1 + av 19).
  2. Whole-file transcription with language forced to Arabic (best quality for Egyptian dialect).
  3. Per-segment language check: if a segment is clearly NOT Arabic (e.g. the user answering
     in Russian/English), re-transcribe it in its own language. Forced-Arabic mode otherwise
     silently TRANSLATES foreign speech into Arabic, which hides who said what.
Output: transcript printed to stdout and saved as <out>/transcript.txt
"""
import argparse
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np
from faster_whisper import WhisperModel

SR = 16000


def to_wav(src: str, dst: str) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ar", str(SR), "-ac", "1", dst],
        check=True,
    )


def load_wav(path: str) -> np.ndarray:
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio")
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    out_dir = args.out or tempfile.mkdtemp(prefix="call_")
    os.makedirs(out_dir, exist_ok=True)
    wav = os.path.join(out_dir, "audio.wav")
    to_wav(args.audio, wav)
    audio = load_wav(wav)
    dur = len(audio) / SR
    print(f"# file: {args.audio}\n# duration: {dur:.1f}s  model: {args.model}\n", flush=True)

    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(
        audio,
        language="ar",
        beam_size=5,
        initial_prompt="مكالمة تليفون باللهجة المصرية",
    )

    lines = []
    for s in segs:
        text, lang = s.text.strip(), "ar"
        chunk = audio[int(max(0, s.start - 0.3) * SR): int(min(dur, s.end + 0.3) * SR)]
        if len(chunk) > SR:  # language check only for >1s chunks
            det, prob, _ = model.detect_language(chunk)
            if det != "ar" and prob >= 0.6:
                sub, _ = model.transcribe(chunk, language=det, beam_size=5)
                alt = " ".join(x.text.strip() for x in sub).strip()
                if alt:
                    text, lang = alt, f"{det} (p={prob:.2f})"
        line = f"[{s.start:6.1f}-{s.end:6.1f}] [{lang}] {text}"
        print(line, flush=True)
        lines.append(line)

    path = os.path.join(out_dir, "transcript.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"\n# saved: {path}", file=sys.stderr)


if __name__ == "__main__":
    main()
