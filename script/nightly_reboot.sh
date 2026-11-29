#!/bin/bash
# Nightly reboot window: reboots the machine during 01:00-01:59 GMT (any timezone/DST safe).
# Runs hourly as a LaunchDaemon (root). With --force it reboots immediately regardless of hour
# (operator test path). Log: /Library/Logs/spot-nightly-reboot.log
LOG=/Library/Logs/spot-nightly-reboot.log
if [[ "${1:-}" == "--force" ]]; then
  echo "$(date -u +%FT%TZ) FORCED reboot (operator test)" >> "$LOG"
  shutdown -r +1
  exit 0
fi
utc_hour=$(date -u +%H)
# Reboot windows every 8 hours: 01:00, 09:00, 17:00 GMT (measured: swap refills
# to ~20 GB within ~10 hours of processing, so an 8-hour cadence bounds it).
if [[ " 01 09 17 " == *" $utc_hour "* ]]; then
  echo "$(date -u +%FT%TZ) scheduled 8-hourly reboot (${utc_hour}:00 GMT window)" >> "$LOG"
  shutdown -r +1
fi
exit 0
