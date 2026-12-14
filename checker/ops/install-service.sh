#!/bin/bash
# Install or reinstall the 24/7 service. A running worker finishes the row in progress first.
#
# The service runs as "spot-checker", a copy of the project's Python under that name. macOS shows this file
# name in its background-activity notices and Login Items, and so do process lists. The project's rule is
# that no long-running process appears as a bare "python" (settings/bin/README.md).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NAME="spot-checker"
NAMED="$REPO/.venv/bin/$NAME"
LABEL="com.spot.checker"
DOMAIN="gui/$(id -u)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

cp -L "$REPO/.venv/bin/python" "$NAMED.new"
mv -f "$NAMED.new" "$NAMED"
(cd "$REPO" && "$NAMED" -B -c 'import openpyxl, checker.service')

sed "s|__REPO__|$REPO|g" "$REPO/checker/ops/$LABEL.plist.template" > "$PLIST.new"
plutil -lint -s "$PLIST.new"

if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
  launchctl bootout "$DOMAIN/$LABEL" || true
  for _ in $(seq 1 150); do
    launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1 || break
    sleep 1
  done
fi
mv -f "$PLIST.new" "$PLIST"
launchctl enable "$DOMAIN/$LABEL"
launchctl bootstrap "$DOMAIN" "$PLIST"
echo "installed and started $LABEL as $NAME"
