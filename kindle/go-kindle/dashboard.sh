#!/bin/sh
APPDIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
SLEEP_PID=''
POWER_HELD=0
cleanup() {
    trap - EXIT INT TERM HUP
    [ -z "$SLEEP_PID" ] || kill "$SLEEP_PID" 2>/dev/null
    if [ "$POWER_HELD" = 1 ]; then
        lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
    fi
    rm -f "$APPDIR/frame.tmp" "$APPDIR/run.lock/pid"
    rmdir "$APPDIR/run.lock" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' INT TERM HUP
. "$APPDIR/config.sh"
. "$APPDIR/battery.sh"
BATTERY_URL=${BATTERY_URL:-${DASHBOARD_URL%/dashboard.png}/api/battery}
case "$REFRESH_SECONDS" in ''|*[!0-9]*) echo 'Invalid REFRESH_SECONDS'; exit 1 ;; esac
[ "$REFRESH_SECONDS" -ge 60 ] || { echo 'REFRESH_SECONDS must be >= 60'; exit 1; }
command -v eips >/dev/null 2>&1 || { echo 'eips is not available'; exit 1; }
if lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null; then
    POWER_HELD=1
else
    echo 'Cannot inhibit screensaver on this firmware; stopping. See README.'
    exit 1
fi
fetch() {
    if command -v curl >/dev/null 2>&1; then
        curl -f -s -S --connect-timeout 10 --max-time 25 -o "$APPDIR/frame.tmp" "$DASHBOARD_URL"
    else
        wget -q -T 25 -O "$APPDIR/frame.tmp" "$DASHBOARD_URL"
    fi
}
report_battery() {
    battery_json=$(read_battery) || { echo 'Battery level unavailable; downloading normally'; return; }
    if command -v curl >/dev/null 2>&1; then
        curl -f -s -S --connect-timeout 10 --max-time 25 -o /dev/null \
            -H 'Content-Type: application/json' -H "Authorization: Bearer ${ADMIN_TOKEN:-}" \
            --data "$battery_json" "$BATTERY_URL"
    else
        wget -q -T 25 -O /dev/null --header='Content-Type: application/json' \
            --header="Authorization: Bearer ${ADMIN_TOKEN:-}" --post-data="$battery_json" "$BATTERY_URL"
    fi
}
while :; do
    report_battery || echo 'Battery report failed; downloading normally'
    if fetch && [ -s "$APPDIR/frame.tmp" ]; then
        signature=$(dd if="$APPDIR/frame.tmp" bs=8 count=1 2>/dev/null | od -An -tx1 | tr -d ' \n\r')
        if [ "$signature" = '89504e470d0a1a0a' ]; then
            mv -f "$APPDIR/frame.tmp" "$APPDIR/frame.png"
            # Do not flash the screen when the network failed or returned HTML.
            [ "$FULL_CLEAR" = 1 ] && eips -c
            eips -g "$APPDIR/frame.png" || echo 'eips failed; check PNG size, orientation and firmware support'
        else
            echo 'Not a PNG; retaining the previous screen'
        fi
    else
        echo 'Download failed; retaining the previous screen'
    fi
    sleep "$REFRESH_SECONDS" &
    SLEEP_PID=$!
    wait "$SLEEP_PID"
    SLEEP_PID=''
done
