#!/usr/bin/env python3
"""Print the fresh unread snapshot: direct chats first, then groups."""
import datetime, json, sys

from common import DATA

SNAPSHOT = DATA / "unread_snapshot.json"
MAX_AGE_MINUTES = 15


def print_chat(chat):
    size = ""
    if chat["kind"] == "group":
        size = f"members: {chat['members'] or 'size unknown'}, "
    print(f"* {chat['title']} ({size}{len(chat['messages'])} unread)")
    for m in chat["messages"]:
        text = m.get("text") or ""
        if m.get("media"):
            spoken = m.get("transcript") or f"no transcript: {m.get('transcript_error', 'empty')}"
            text = f"{text} [{m['media']}: {spoken}]".strip()
        print(f"    [{m['date'][:16]} UTC] {m['sender_name']}: {text or '[attachment without text]'}")


def main():
    if not SNAPSHOT.exists():
        sys.exit("No unread_snapshot.json. Run unread_snapshot.py first.")
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    created = datetime.datetime.strptime(data["created_at"], "%Y-%m-%dT%H:%M:%S%z")
    age = (datetime.datetime.now(datetime.timezone.utc) - created).total_seconds() / 60
    if age > MAX_AGE_MINUTES:
        print(f"STALE SNAPSHOT: {age:.0f} min old. Run unread_snapshot.py again and check its errors.")
        sys.exit(2)

    days = data.get("max_age_days", 10)
    chats = data.get("chats", [])
    print(f"=== TELEGRAM UNREAD, last {days} days ===")
    for title, kind in (("DIRECT CHATS", "dm"), ("GROUPS", "group")):
        found = [c for c in chats if c.get("kind") == kind]
        if found:
            print(f"\n{title}:")
            for c in found:
                print_chat(c)
    failed = [c for c in chats if "error" in c]
    if failed:
        print(f"\nCOULD NOT READ {len(failed)} chat(s):")
        for c in failed:
            print(f"* {c['chat_id']}: {c['error']}")
    if not chats:
        print("Nothing unread.")


if __name__ == "__main__":
    main()
