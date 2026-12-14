#!/bin/sh
APPDIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
LOCK="$APPDIR/run.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
    if [ -r "$LOCK/pid" ]; then
        read -r oldpid < "$LOCK/pid"
        case "$oldpid" in ''|*[!0-9]*) oldpid=0 ;; esac
        if [ "$oldpid" -gt 1 ] && [ -r "/proc/$oldpid/cmdline" ] &&
            tr '\000' ' ' < "/proc/$oldpid/cmdline" | grep -F "$APPDIR/dashboard.sh" >/dev/null; then
            exit 0
        fi
    else
        # Another start may still be writing its PID. Do not race it.
        exit 0
    fi
    rm -f "$LOCK/pid"
    rmdir "$LOCK" 2>/dev/null || exit 1
    mkdir "$LOCK" 2>/dev/null || exit 1
fi
nohup sh "$APPDIR/dashboard.sh" >> "$APPDIR/dashboard.log" 2>&1 < /dev/null &
echo "$!" > "$LOCK/pid"
