"""One-time interactive login. Run it yourself in a terminal: python login.py"""
import asyncio

from telethon import TelegramClient

from common import DATA, SESSION, load_config


async def main():
    cfg = load_config()
    DATA.mkdir(parents=True, exist_ok=True)
    client = TelegramClient(str(SESSION), int(cfg["api_id"]), cfg["api_hash"])
    await client.start(phone=cfg.get("phone") or None)  # asks for the code and 2FA password
    me = await client.get_me()
    print(f"Logged in as {me.first_name}. Session saved to {SESSION}")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
