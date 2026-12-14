#!/bin/bash
# {spot}'s keeper of the model server. The launchd job com.ollama.serve runs it at login and again about
# every 30 seconds (it exits 1 on purpose, so that launchd keeps calling it).
#
# 1. Puts {spot}'s server setting into this login session, so that the Ollama app hands it to its server.
# 2. If a model server runs without the setting (when the Mac starts, the app is quicker than step 1),
#    restarts the Ollama app: at most once per start of the Mac, so it can never loop.
# 3. If nothing serves port 11434, starts the server itself, with the same setting.
#
# The setting: one request slot. {spot} sends one request at a time; a second slot only reserves memory
# (about 1.7 GB), on a Mac where the model leaves very little.
#
#   --check   say what it would do now; change nothing
PARALLEL=1
MODELS=/Users/Shared/Models
OLLAMA=${SPOT_GUARD_TEST_OLLAMA:-/Applications/Ollama.app/Contents/Resources/ollama}
STAMP=${SPOT_GUARD_TEST_STAMP:-/Users/Shared/Projects/spot/runs/checker/ollama-guard.restarted-for-boot}
APP_JOB="gui/$(id -u)/com.ollama.ollama"
WANT="OLLAMA_NUM_PARALLEL=$PARALLEL"
CHECK=0
[ "${1:-}" = "--check" ] && CHECK=1

say() { echo "$(date '+%Y-%m-%d %H:%M:%S') spot-ollama-guard: $*"; }

if [ "$(launchctl getenv OLLAMA_NUM_PARALLEL)" != "$PARALLEL" ]; then
  if [ "$CHECK" = 1 ]; then
    say "would set $WANT for this login session"
  else
    launchctl setenv OLLAMA_NUM_PARALLEL "$PARALLEL" && say "set $WANT for this login session"
  fi
fi

server=$(pgrep -f 'Resources/ollama serve$' | head -1)
if [ -n "$server" ]; then
  case " $(ps eww -o command= -p "$server" 2>/dev/null) " in
    *" $WANT "*)
      [ "$CHECK" = 1 ] && say "the model server (pid $server) has $WANT: nothing to do"
      exit 1 ;;
  esac
  boot=$(sysctl -n kern.boottime | sed -n 's/^{ sec = \([0-9][0-9]*\),.*/\1/p')
  if [ -z "$boot" ] || [ "$(cat "$STAMP" 2>/dev/null)" = "$boot" ]; then
    [ "$CHECK" = 1 ] && say "the model server lacks $WANT, but the app was already restarted once since this Mac started: left alone"
    exit 1
  fi
  if [ "$CHECK" = 1 ]; then
    say "would restart the Ollama app once, so that its server gets $WANT"
    exit 1
  fi
  # Recorded first: if the restart cannot be remembered, there is none, so it can never repeat.
  if ! echo "$boot" > "$STAMP"; then
    say "could not record the restart; the Ollama app is left as it is"
    exit 1
  fi
  say "the model server (pid $server) runs without $WANT: restarting the Ollama app once"
  launchctl kickstart -k "$APP_JOB" || say "restarting the Ollama app failed"
  exit 1
fi

if lsof -nP -iTCP:11434 -sTCP:LISTEN >/dev/null 2>&1; then
  exit 1
fi
if [ "$CHECK" = 1 ]; then
  say "nothing serves port 11434: would start the server with $WANT"
  exit 1
fi
say "nothing serves port 11434: starting the server with $WANT"
export OLLAMA_NUM_PARALLEL="$PARALLEL" OLLAMA_MODELS="$MODELS"
exec "$OLLAMA" serve
