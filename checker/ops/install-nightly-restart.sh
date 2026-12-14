#!/bin/sh
# Install {spot}'s nightly 1:00 restart, or remove it with --remove. Needs sudo; type the password only
# in the terminal. It copies the job into root-owned places and loads it. It restarts nothing.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
LABEL=com.spot.nightly-restart
DIR="/Library/Application Support/spot"
SCRIPT="$DIR/spot-nightly-restart"
PLIST="/Library/LaunchDaemons/$LABEL.plist"

if [ "$(id -u)" != 0 ]; then
  echo "run this with sudo" >&2
  exit 1
fi

if [ "${1:-}" = "--remove" ]; then
  launchctl bootout "system/$LABEL" 2>/dev/null || true
  rm -f "$PLIST" "$SCRIPT"
  rmdir "$DIR" 2>/dev/null || true
  echo "NIGHTLY-RESTART-REMOVED"
  exit 0
fi
if [ "$#" -ne 0 ]; then
  echo "unknown arguments: $*" >&2
  exit 2
fi

sh -n "$HERE/spot-nightly-restart"
plutil -lint "$HERE/$LABEL.plist" >/dev/null

install -d -o root -g wheel -m 755 "$DIR"
install -o root -g wheel -m 755 "$HERE/spot-nightly-restart" "$SCRIPT"
install -o root -g wheel -m 644 "$HERE/$LABEL.plist" "$PLIST"

launchctl bootout "system/$LABEL" 2>/dev/null || true
launchctl enable "system/$LABEL"
launchctl bootstrap system "$PLIST"
launchctl print "system/$LABEL" >/dev/null

"$SCRIPT" --check
echo "NIGHTLY-RESTART-INSTALLED"
