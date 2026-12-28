#!/usr/bin/env bash
# Studio keep-alive installer — keeps a Lightning AI Studio from idle-sleeping.
#
# One line to run INSIDE the studio terminal:
#   curl -fsSL https://raw.githubusercontent.com/vikki-studio/qubiex/main/.github/scripts/studio-keepalive-install.sh | bash
#
# Resets the ~10 min idle timer with a tiny CPU + file burst every 110 s, so the
# studio never goes idle. Survives restarts when a user systemd session exists;
# falls back to a detached nohup process otherwise.
set -euo pipefail

DIR="$HOME/.hermes/scripts"
STATE="$HOME/.hermes/cache/studio-keepalive"
UNIT_DIR="$HOME/.config/systemd/user"
PY="$(command -v python3 || command -v python)"

if [ -z "$PY" ]; then
  echo "ERROR: python3 not found" >&2
  exit 1
fi

mkdir -p "$DIR" "$STATE" "$UNIT_DIR"

# ---------------------------------------------------------------- worker ----
cat > "$DIR/studio_keepalive.py" <<'PYEOF'
#!/usr/bin/env python3
"""Reset the Lightning Studio idle timer with a small burst of real activity."""
import hashlib
import pathlib
import time

INTERVAL = 110   # seconds between bursts
BURST = 0.35     # seconds of real CPU work per burst
STATE = pathlib.Path.home() / ".hermes" / "cache" / "studio-keepalive"


def burn(seconds):
    end = time.time() + seconds
    h = hashlib.sha256()
    n = 0
    while time.time() < end:
        h.update(str(n).encode())
        n += 1
    return int(h.hexdigest()[:8], 16)


def main():
    STATE.mkdir(parents=True, exist_ok=True)
    heartbeat = STATE / "heartbeat"
    log = STATE / "keepalive.log"
    print(f"studio-keepalive: interval={INTERVAL}s burst={BURST}s", flush=True)
    while True:
        try:
            checksum = burn(BURST)
            heartbeat.write_text(f"{time.time():.0f} {checksum}\n")
            line = f"{time.strftime('%Y-%m-%dT%H:%M:%S')} ok sum={checksum}\n"
            with log.open("a") as fh:
                fh.write(line)
            if log.stat().st_size > 200_000:
                log.write_text(line)
            print(line.strip(), flush=True)
        except Exception as exc:
            print(f"studio-keepalive error: {type(exc).__name__}: {exc}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
PYEOF

echo "worker written: $DIR/studio_keepalive.py"

# ------------------------------------------------------- systemd (preferred) -
if command -v systemctl >/dev/null 2>&1; then
  cat > "$UNIT_DIR/studio-keepalive.service" <<UNITEOF
[Unit]
Description=Lightning Studio idle-timer keep-alive
After=network.target

[Service]
Type=simple
ExecStart=$PY $DIR/studio_keepalive.py
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
UNITEOF

  if systemctl --user daemon-reload 2>/dev/null \
     && systemctl --user enable --now studio-keepalive.service 2>/dev/null; then
    sleep 4
    if systemctl --user is-active --quiet studio-keepalive.service; then
      echo "INSTALLED via systemd: studio-keepalive.service is active + enabled"
      echo "check: systemctl --user status studio-keepalive.service --no-pager"
      echo "heartbeat: cat $STATE/heartbeat"
      exit 0
    fi
  fi
  echo "systemd not usable here, falling back to nohup"
fi

# ------------------------------------------------------------- nohup fallback -
if [ -f "$STATE/keepalive.pid" ]; then
  OLD="$(cat "$STATE/keepalive.pid" 2>/dev/null || true)"
  [ -n "${OLD:-}" ] && kill "$OLD" 2>/dev/null || true
fi

nohup "$PY" "$DIR/studio_keepalive.py" > "$STATE/service.log" 2>&1 &
echo $! > "$STATE/keepalive.pid"
sleep 4

if kill -0 "$(cat "$STATE/keepalive.pid")" 2>/dev/null; then
  echo "INSTALLED via nohup: pid $(cat "$STATE/keepalive.pid")"
  echo "check: tail -f $STATE/keepalive.log"
  echo "heartbeat: cat $STATE/heartbeat"
else
  echo "ERROR: keep-alive failed to start; see $STATE/service.log" >&2
  exit 1
fi
