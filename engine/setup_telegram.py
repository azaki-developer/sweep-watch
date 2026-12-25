"""Connects your own bot to your own chat. Run it once, after you put the token into secrets.env:
  python -m engine.setup_telegram
It shows a number. Send that number to your bot. Only the chat that sends the right number is saved,
so a stranger who finds your bot gets nothing."""
import random
import re
import sys
import time

from . import telegram


def main():
    try:
        me = telegram.call("getMe")
    except RuntimeError as e:
        sys.exit(f"Problem: {e}\nPut the token into {telegram.FILE} after TELEGRAM_TOKEN= and save the file.")
    code = str(random.randint(1000, 9999))
    print(f"Your bot is @{me['username']}.\nOpen it in Telegram, press Start, and send it this number:  {code}\nWaiting for 5 minutes...", flush=True)
    last, end = 0, time.time() + 300
    while time.time() < end:
        for u in telegram.call("getUpdates", wait=40, offset=last, timeout=25):
            last, msg = u["update_id"] + 1, u.get("message") or {}
            if (msg.get("text") or "").strip() == code and msg["chat"]["type"] == "private":
                old = telegram.FILE.read_text(encoding="utf-8-sig")
                new, n = re.subn(r"(?m)^TELEGRAM_CHAT_ID=.*$", f"TELEGRAM_CHAT_ID={msg['chat']['id']}", old)
                telegram.FILE.write_text(new if n else old.rstrip() + f"\nTELEGRAM_CHAT_ID={msg['chat']['id']}\n", encoding="utf-8")
                telegram.send("✅ Connected. Alerts from Sweep Watch will come here.")
                print(f"Done. Your chat number is {msg['chat']['id']} (you need it for GitHub too). It is saved in secrets.env.")
                return
    sys.exit("No message with that number came. Start it again.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
