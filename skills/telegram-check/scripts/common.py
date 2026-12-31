"""Where the data lives and how the config is read. Code and personal data are kept apart."""
import json, os, pathlib, sys

DATA = pathlib.Path(os.environ.get("TELEGRAM_CLIENT_DIR") or pathlib.Path.home() / ".telegram-check")
CONFIG = DATA / "config.json"
SESSION = DATA / "user.session"


def load_config() -> dict:
    if not CONFIG.exists():
        raise SystemExit(f"Missing {CONFIG}. Copy config.example.json there and fill it in (see README.md).")
    return json.loads(CONFIG.read_text(encoding="utf-8-sig"))


for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8", errors="replace")
