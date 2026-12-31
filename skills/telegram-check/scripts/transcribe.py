"""
Local speech-to-text for Telegram voice messages and video notes (faster-whisper).
Audio stays on this machine: it is downloaded to a temp folder, transcribed, deleted.
The model is taken from the local cache only; download it once with
"python transcribe.py --download". Override the model with WHISPER_MODEL.
"""
import os, asyncio, tempfile, pathlib, subprocess
from concurrent.futures import ThreadPoolExecutor

# Anaconda ships a second copy of Intel OpenMP, which aborts the process (OMP: Error #15).
# Intel calls this flag an unsupported workaround; a separate venv would avoid the need for it.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

MODEL_NAME = os.environ.get("WHISPER_MODEL", "large-v3-turbo")

_model = None
# One worker: Whisper is heavy, voice messages are processed one at a time.
_worker = ThreadPoolExecutor(max_workers=1)


def media_kind(message):
    if message.voice:
        return "voice"
    if message.video_note:
        return "video_note"
    return None


def decode_audio(path: str):
    """16 kHz mono float32 via ffmpeg (faster-whisper's own PyAV decoder breaks on some av versions)."""
    import numpy as np
    pcm = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(pcm, np.float32)


def transcribe_file(path: str) -> str:
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        _model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8", local_files_only=True)
    segments, _info = _model.transcribe(decode_audio(path), vad_filter=True)
    return " ".join(s.text.strip() for s in segments).strip()


async def add_transcript(message, record: dict):
    """Add "media" and "transcript" (or "transcript_error") to record. Never raises."""
    kind = media_kind(message)
    if not kind:
        return
    record["media"] = kind
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = await message.download_media(file=str(pathlib.Path(tmp) / "audio"))
            loop = asyncio.get_running_loop()
            record["transcript"] = await loop.run_in_executor(_worker, transcribe_file, path)
    except Exception as e:
        record["transcript_error"] = f"{type(e).__name__}: {e}"


if __name__ == "__main__":
    import sys
    if sys.argv[1:] != ["--download"]:
        raise SystemExit("Usage: python transcribe.py --download")
    from faster_whisper import WhisperModel
    WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")
    print(f"Model {MODEL_NAME} is ready.")
