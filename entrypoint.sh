#!/bin/sh
set -eu

DATA_DIR="${DATA_DIR:-/var/data}"
LOCAL_BOT_API="${LOCAL_BOT_API:-1}"
mkdir -p "$DATA_DIR"
rm -f "$DATA_DIR/ffmpeg.pid" "$DATA_DIR/playlist_concat.txt"

if [ "$LOCAL_BOT_API" = "1" ] || [ "$LOCAL_BOT_API" = "true" ]; then
  : "${TELEGRAM_API_ID:?Set TELEGRAM_API_ID in Render environment variables}"
  : "${TELEGRAM_API_HASH:?Set TELEGRAM_API_HASH in Render environment variables}"
fi

# Seed the persistent disk on first boot. Never copy secrets or runtime logs.
if [ -d /app/data ]; then
  for source in /app/data/*; do
    [ -f "$source" ] || continue
    name="$(basename "$source")"
    case "$name" in
      .stream_key|ffmpeg.log|ffmpeg.pid|playlist_concat.txt|youtube_token.json|*.normalizing.mp4)
        continue ;;
    esac
    if [ ! -e "$DATA_DIR/$name" ]; then
      cp "$source" "$DATA_DIR/$name"
    fi
  done
fi

# Convert the included videos to identical stream parameters before first use.
python /app/prepare_playlist.py

API_PID=""
BOT_PID=""
cleanup() {
  if [ -n "$BOT_PID" ]; then kill -TERM "$BOT_PID" 2>/dev/null || true; fi
  if [ -n "$API_PID" ]; then kill -TERM "$API_PID" 2>/dev/null || true; fi
  if [ -n "$BOT_PID" ]; then wait "$BOT_PID" 2>/dev/null || true; fi
  if [ -n "$API_PID" ]; then wait "$API_PID" 2>/dev/null || true; fi
}
trap cleanup INT TERM

if [ "$LOCAL_BOT_API" = "1" ] || [ "$LOCAL_BOT_API" = "true" ]; then
  # Telegram requires logOut from the hosted API before switching to a local server.
  python /app/logout_cloud_api.py

  mkdir -p "$DATA_DIR/telegram-bot-api" "$DATA_DIR/telegram-bot-api/tmp"
  telegram-bot-api \
    --api-id "$TELEGRAM_API_ID" \
    --api-hash "$TELEGRAM_API_HASH" \
    --local \
    --http-port 8081 \
    --http-ip-address 127.0.0.1 \
    --dir "$DATA_DIR/telegram-bot-api" \
    --temp-dir "$DATA_DIR/telegram-bot-api/tmp" &
  API_PID=$!

  python - <<'PY'
import socket
import sys
import time
for _ in range(60):
    try:
        with socket.create_connection(("127.0.0.1", 8081), timeout=2):
            print("[telegram-api] Local Bot API is ready.", flush=True)
            break
    except OSError:
        time.sleep(1)
else:
    print("[telegram-api] Local Bot API did not start within 60 seconds.", file=sys.stderr)
    raise SystemExit(1)
PY
else
  echo "[telegram-api] Local Bot API disabled; Telegram's hosted 20 MB download limit applies." >&2
fi

python /app/bot.py &
BOT_PID=$!
set +e
wait "$BOT_PID"
STATUS=$?
set -e
cleanup
trap - INT TERM
exit "$STATUS"
