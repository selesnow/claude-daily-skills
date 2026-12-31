#!/usr/bin/env python3
"""
Read-only snapshot of unread messages for the already-logged-in MTProto session.
Uses the session created by login.py.
Does NOT send messages and does NOT mark messages as read.
Run:  python unread_snapshot.py
"""
import sys, json, time, pathlib, asyncio, os, shutil

from telethon import TelegramClient
from common import DATA as HERE, SESSION, load_config
from transcribe import add_transcript

OUT = HERE / "unread_snapshot.json"
EXCLUDED = HERE / "excluded_chats.json"


def load_excluded() -> set:
    """Chat titles (case-insensitive) or numeric chat ids that are never collected."""
    if not EXCLUDED.exists():
        return set()
    return {str(x).strip().casefold() for x in json.loads(EXCLUDED.read_text(encoding="utf-8-sig"))}


def make_readonly_session_copy() -> pathlib.Path:
    """Listener holds user.session open; SQLite locks concurrent readers.
    Work on a throwaway copy and delete it when done."""
    tmp = HERE / f"_snap_{os.getpid()}.session"
    shutil.copy(SESSION, tmp)
    j = SESSION.with_name(SESSION.name + "-journal")
    if j.exists():
        shutil.copy(j, tmp.with_name(tmp.name + "-journal"))
    return tmp


async def main():
    if not SESSION.exists():
        raise SystemExit("No session yet. Run 'python login.py' once and log in first.")
    cfg = load_config()
    max_members = int(cfg.get("max_group_members", 20))
    max_age_days = int(cfg.get("max_age_days", 10))
    cutoff = time.time() - max_age_days * 86400
    excluded = load_excluded()
    tmp_session = make_readonly_session_copy()
    client = TelegramClient(str(tmp_session), int(cfg["api_id"]), cfg["api_hash"])
    await client.connect()
    if not await client.is_user_authorized():
        await client.disconnect()
        for p in HERE.glob(f"_snap_{os.getpid()}.session*"):
            p.unlink(missing_ok=True)
        raise SystemExit("Not authorized. Run 'python login.py' and log in again.")

    try:
        results = []
        async for d in client.iter_dialogs():
            try:
                if not d.is_user and not d.is_group:
                    continue  # skip channels/broadcasts
                if d.unread_count == 0:
                    continue
                if str(d.id) in excluded or (d.name or "").strip().casefold() in excluded:
                    continue
                entity = d.entity
                if d.is_user:
                    if getattr(entity, "bot", False):
                        continue
                    title = " ".join(filter(None, [getattr(entity, 'first_name', ''), getattr(entity, 'last_name', '')])) or getattr(entity, 'username', '') or f"user_{d.id}"
                    kind = "dm"
                    members = None
                else:
                    title = d.name or f"group_{d.id}"
                    kind = "group"
                    members = getattr(entity, "participants_count", None)
                    if not members:  # None or 0 means unknown for megagroups
                        try:
                            members = (await client.get_participants(d.entity, limit=0)).total
                        except Exception:
                            members = None
                    if members is not None and members <= 0:
                        members = None  # unknown; don't treat as a small group
                    if members is not None and members > max_members:
                        continue

                msgs = []
                async for m in client.iter_messages(d.entity, limit=d.unread_count):
                    if not m.date or m.date.timestamp() < cutoff:
                        break  # newest first; older ones are out of scope
                    if m.out:
                        continue
                    sender = await m.get_sender()
                    sender_name = " ".join(filter(None, [getattr(sender, 'first_name', ''), getattr(sender, 'last_name', '')])) or getattr(sender, 'username', '') if sender else "?"
                    record = {
                        "id": m.id,
                        "date": m.date.isoformat(),
                        "sender_id": m.sender_id,
                        "sender_name": sender_name,
                        "text": m.raw_text or "",
                    }
                    await add_transcript(m, record)
                    msgs.append(record)
                if not msgs:
                    continue
                results.append({
                    "chat_id": d.id,
                    "title": title,
                    "kind": kind,
                    "members": members,
                    "unread_count": len(msgs),
                    "messages": msgs,
                })
            except Exception as e:
                results.append({"chat_id": d.id, "error": str(e)})

        snapshot = {"created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "max_age_days": max_age_days, "chats": results}
        OUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Wrote {OUT} with {len(results)} chats. Total unread messages: {sum(c.get('unread_count',0) for c in results)}")
    finally:
        await client.disconnect()
        for p in HERE.glob(f"_snap_{os.getpid()}.session*"):
            p.unlink(missing_ok=True)


if __name__ == "__main__":
    asyncio.run(main())
