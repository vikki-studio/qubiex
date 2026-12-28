#!/data/data/com.termux/files/usr/bin/bash
# Lightning Studio instant-wake watcher for Termux.
#
# Polls `lightning studio status` every 60 s and starts the Studio the moment it
# is down. Zero LLM cost, no API key, no cron — uses your existing CLI login.
#
# install:
#   pkg install -y termux-api
#   termux-wake-lock
#   bash studio_watch.sh &
#
# stop:  bash studio_watch.sh stop

set -uo pipefail

STUDIOS=("scratch-studio-devbox" "vikashraoa2343-devbox")
INTERVAL=60
LOGDIR="$HOME/.lightning-watch"
LOG="$LOGDIR/watch.log"
PIDFILE="$LOGDIR/watch.pid"
MAXLOG=200000

mkdir -p "$LOGDIR"

if [ "${1:-}" = "stop" ]; then
  if [ -f "$PIDFILE" ]; then
    kill "$(cat "$PIDFILE")" 2>/dev/null && echo "watcher stopped"
    rm -f "$PIDFILE"
  else
    echo "watcher not running"
  fi
  exit 0
fi

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
  echo "watcher already running (pid $(cat "$PIDFILE"))"
  exit 0
fi

echo $$ > "$PIDFILE"
command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock 2>/dev/null

log() {
  printf '%s %s\n' "$(date '+%Y-%m-%dT%H:%M:%S')" "$*" >> "$LOG"
  # keep the log bounded
  if [ "$(wc -c < "$LOG" 2>/dev/null || echo 0)" -gt "$MAXLOG" ]; then
    tail -n 500 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
  fi
}

# true when the studio's reported status means "no machine running"
is_down() {
  case "$1" in
    *Stopped*|*stopped*|*STOPPED*|*Not\ found*|*not\ found*|*Unknown*|"") return 0 ;;
    *) return 1 ;;
  esac
}

log "watcher started pid=$$ interval=${INTERVAL}s studios=${STUDIOS[*]}"

while true; do
  for s in "${STUDIOS[@]}"; do
    out="$(timeout 45 lightning studio status "$s" 2>&1)"
    rc=$?

    # CLI/network failure: log once and skip, never spam starts
    if [ $rc -ne 0 ]; then
      log "[$s] status check failed rc=$rc :: $(printf '%s' "$out" | tr '\n' ' ' | cut -c1-160)"
      continue
    fi

    if is_down "$out"; then
      log "[$s] DOWN (${out:0:80}) -> starting"
      start_out="$(timeout 180 lightning studio start "$s" 2>&1)"
      if [ $? -eq 0 ]; then
        log "[$s] START OK"
      else
        log "[$s] START FAILED :: $(printf '%s' "$start_out" | tr '\n' ' ' | cut -c1-200)"
      fi
    fi
  done
  sleep "$INTERVAL"
done
