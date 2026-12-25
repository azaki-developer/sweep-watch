"""Sends messages with your own Telegram bot. The token comes from the environment (GitHub secret) or from secrets.env (PC).
  python -m engine.telegram          sends one test message"""
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "secrets.env"


def keys():
    k = {n: os.environ.get(n, "").strip() for n in ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID")}
    if FILE.exists():
        for line in FILE.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                n, v = line.split("=", 1)
                if n.strip() in k and not k[n.strip()]:
                    k[n.strip()] = v.strip().strip("\"'").strip()
    return k["TELEGRAM_TOKEN"], k["TELEGRAM_CHAT_ID"]


def call(method, wait=20, **data):
    """No error message ever contains the token."""
    token, _ = keys()
    if not re.fullmatch(r"\d+:[\w-]{30,}", token):
        raise RuntimeError("the Telegram token looks wrong. It should look like 123456789:AbC..." if token else "no Telegram token yet")
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=urllib.parse.urlencode(data).encode())
    try:
        with urllib.request.urlopen(req, timeout=wait) as f:
            return json.loads(f.read())["result"]
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read())["description"]
        except Exception:
            why = f"error {e.code}"
        raise RuntimeError(f"Telegram says: {why}") from None
    except Exception as e:
        raise RuntimeError(f"Telegram is not reachable ({type(e).__name__})") from None


def send(text, quiet=False):
    _, chat = keys()
    for attempt in range(3):
        try:
            return call("sendMessage", chat_id=chat, text=text, parse_mode="HTML", disable_web_page_preview="true",
                        disable_notification="true" if quiet else "false")
        except RuntimeError as e:
            if "not reachable" not in str(e) or attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    where = "GitHub" if os.environ.get("GITHUB_ACTIONS") else "your PC"
    send(os.environ.get("TEXT") or f"✅ Test message from {where}. This connection works.")
    print("sent, look at your phone")
