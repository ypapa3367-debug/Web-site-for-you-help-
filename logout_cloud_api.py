"""Deregister the bot from Telegram's hosted Bot API once before local API use."""
import hashlib
import json
import os
import urllib.request
from pathlib import Path

TOKEN = os.getenv("BOT_TOKEN", "").strip()
DATA = Path(os.getenv("DATA_DIR", "/var/data"))
MARKER = DATA / ".cloud_api_logged_out"


def main() -> None:
    token_fingerprint = hashlib.sha256(TOKEN.encode("utf-8")).hexdigest()
    if MARKER.exists() and MARKER.read_text(encoding="utf-8").strip() == token_fingerprint:
        print("[telegram-api] Cloud Bot API logout already completed for this bot token.", flush=True)
        return
    if not TOKEN:
        raise SystemExit("BOT_TOKEN is required before enabling Local Bot API.")

    url = f"https://api.telegram.org/bot{TOKEN}/logOut"
    request = urllib.request.Request(url, data=b"", method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise SystemExit(f"Could not switch bot to Local Bot API: {exc}")

    if not payload.get("ok") or payload.get("result") is not True:
        raise SystemExit("Telegram logOut failed: " + str(payload.get("description", "unknown error")))

    MARKER.write_text(token_fingerprint + "\n", encoding="utf-8")
    try:
        MARKER.chmod(0o600)
    except OSError:
        pass
    print("[telegram-api] Bot deregistered from hosted API; local API can start.", flush=True)


if __name__ == "__main__":
    main()
