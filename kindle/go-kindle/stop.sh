#!/bin/sh
APPDIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
if [ -r "$APPDIR/run.lock/pid" ]; then
    read -r runner < "$APPDIR/run.lock/pid"
    case "$runner" in ''|*[!0-9]*) exit 1 ;; esac
    if [ "$runner" -gt 1 ] && [ -r "/proc/$runner/cmdline" ] &&
        tr '\000' ' ' < "/proc/$runner/cmdline" | grep -F "$APPDIR/dashboard.sh" >/dev/null; then
        kill "$runner"
        exit 0
    fi
fi
# Recover from a previously interrupted session. Never stop the powerd service.
lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
rm -f "$APPDIR/run.lock/pid"
rmdir "$APPDIR/run.lock" 2>/dev/null || true
