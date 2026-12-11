#!/usr/bin/env bash
# Install gq for the current user. Idempotent; touches nothing outside $HOME.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN="${HOME}/.local/bin"
HOOKS="${HOME}/.claude/hooks"

mkdir -p "$BIN"
ln -sf "$HERE/gq" "$BIN/gq"
ln -sf "$HERE/gq" "$BIN/gpu-queue"      # the same command under the project's name
echo "→ $BIN/gq (and $BIN/gpu-queue)"

case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "!  $BIN is not on PATH; add: export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac

if [[ -d "${HOME}/.claude" ]]; then
  mkdir -p "$HOOKS"
  ln -sf "$HERE/hooks/gq_guard.py" "$HOOKS/gq_guard.py"
  echo "→ $HOOKS/gq_guard.py"
  echo
  echo "To make Claude Code sessions route GPU work through the queue, add this to"
  echo "~/.claude/settings.json (merge with any existing hooks):"
  cat <<'JSON'
  "hooks": {
    "PreToolUse": [{
      "matcher": "Bash",
      "hooks": [{ "type": "command",
                  "command": "python3 ~/.claude/hooks/gq_guard.py",
                  "timeout": 10 }]
    }]
  }
JSON
  echo
  echo "and copy docs/CLAUDE.md into ~/.claude/CLAUDE.md so every session reads the rules."
fi

# optional: lets clicking a project in the dashboard raise its editor window
python3 -c "import Xlib" 2>/dev/null || \
  echo "note: pip install --user python-xlib  enables click-to-focus in the dashboard"

# Run the daemon as a systemd --user service with linger: up at boot, restarted if it
# dies, jobs a reboot killed re-queued. Falls back to start-on-first-command where
# there is no user systemd (containers, some servers).
"$BIN/gq" daemon install || "$BIN/gq" daemon start
"$BIN/gq" status
