#!/usr/bin/env python3
"""
Local MTProto listener for your OWN Telegram account.
- Optional: only needed for message history (inbox.jsonl) and for sending.
- Appends every incoming message to inbox.jsonl
- Only with "allow_send": true in config.json, polls outbox.jsonl: lines {"chat": <int chat_id>, "text": "..."} are sent
  and then removed from outbox (moved to sent.jsonl).
Run:  python listener.py
Log in once with login.py before the first run.
"""
import sys, os, json, time, asyncio, pathlib

from telethon import TelegramClient, events
from common import DATA as HERE, SESSION, load_config
from transcribe import add_transcript

INBOX = HERE / "inbox.jsonl"
OUTBOX = HERE / "outbox.jsonl"
SENT = HERE / "sent.jsonl"


def append(path: pathlib.Path, obj: dict):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


async def outbox_poller(client: TelegramClient):
    while True:
        await asyncio.sleep(1.5)
        if not OUTBOX.exists() or OUTBOX.stat().st_size == 0:
            continue
        try:
            lines = [l for l in OUTBOX.read_text(encoding="utf-8").splitlines() if l.strip()]
        except OSError:
            continue
        if not lines:
            continue
        remaining = []
        for line in lines:
            try:
                cmd = json.loads(line)
                chat = int(cmd["chat"]); text = str(cmd["text"])
            except Exception as e:
                append(SENT, {"error": f"bad outbox line: {e}", "raw": line, "ts": time.time()})
                continue
            try:
                await client.send_message(chat, text)
                append(SENT, {"chat": chat, "text": text, "status": "sent", "ts": time.time()})
            except Exception as e:
                append(SENT, {"chat": chat, "text": text, "status": f"error: {e}", "ts": time.time()})
                remaining.append(line)
        # rewrite outbox with only failed lines
        OUTBOX.write_text("\n".join(remaining) + ("\n" if remaining else ""), encoding="utf-8")


async def main():
    cfg = load_config()
    client = TelegramClient(str(SESSION), int(cfg["api_id"]), cfg["api_hash"])

    @client.on(events.NewMessage(incoming=True))
    async def handler(event):
        peer = await event.get_chat()
        sender = await event.get_sender()
        rec = {
            "ts": time.time(),
            "chat_id": event.chat_id,
            "chat_title": getattr(peer, "title", None) or getattr(peer, "username", None),
            "sender_id": event.sender_id,
            "sender_name": (getattr(sender, "first_name", "") + " " + (getattr(sender, "last_name", "") or "")).strip() or getattr(sender, "username", None),
            "message_id": event.message.id,
            "text": event.raw_text or "",
        }
        await add_transcript(event.message, rec)
        append(INBOX, rec)
        print(f"[{rec['chat_title']}] {rec['sender_name']}: {(rec['text'] or rec.get('transcript', ''))[:120]}")

    await client.start(phone=cfg.get("phone") or None)
    me = await client.get_me()
    print(f"Logged in as {me.first_name} (@{me.username}) id={me.id}")
    poller = asyncio.create_task(outbox_poller(client)) if cfg.get("allow_send") else None
    print("Listening... incoming -> inbox.jsonl" + ("   send via outbox.jsonl" if poller else "   sending is off"))
    await client.run_until_disconnected()
    if poller:
        poller.cancel()


if __name__ == "__main__":
    asyncio.run(main())
