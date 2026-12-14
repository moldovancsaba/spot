#!/bin/bash
# Install or reinstall the daily 00:45 SQLite database backup agent (keeps 14 rolling backups).
# Runs in the user's gui launchd domain as "spot-backup" so backup files stay user-owned and never collide
# with the 01:00 root nightly restart.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NAME="spot-backup"
NAMED="$REPO/.venv/bin/$NAME"
LABEL="com.spot.daily-backup"
DOMAIN="gui/$(id -u)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

cp -L "$REPO/.venv/bin/python" "$NAMED.new"
mv -f "$NAMED.new" "$NAMED"
(cd "$REPO" && "$NAMED" -B -c 'import checker.sovereignty')

sed "s|__REPO__|$REPO|g" "$REPO/checker/ops/$LABEL.plist.template" > "$PLIST.new"
plutil -lint -s "$PLIST.new"

if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  launchctl bootout "$DOMAIN/$LABEL" || true
fi
mv -f "$PLIST.new" "$PLIST"
launchctl enable "$DOMAIN/$LABEL"
launchctl bootstrap "$DOMAIN" "$PLIST"
echo "installed $LABEL as $NAME (daily at 00:45, keeping 14 backups)"
