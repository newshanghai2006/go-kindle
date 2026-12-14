#!/bin/sh
# Sourced by dashboard.sh. Prints JSON only when a real percentage is available.
battery_percent() {
    battery_value=$(printf '%s' "$1" | tr -d ' \t\r\n')
    battery_value=${battery_value%\%}
    case "$battery_value" in ''|*[!0-9]*) return 1 ;; esac
    # Drop leading zeroes so the JSON number is valid, including at 0%.
    battery_value=$(printf '%s' "$battery_value" | sed 's/^0*//')
    battery_value=${battery_value:-0}
    [ "${#battery_value}" -le 3 ] && [ "$battery_value" -le 100 ] || return 1
    printf '%s' "$battery_value"
}

read_battery() {
    battery_level=''
    battery_charging=null
    if command -v lipc-get-prop >/dev/null 2>&1; then
        if battery_raw=$(lipc-get-prop com.lab126.powerd battLevel 2>/dev/null); then
            battery_level=$(battery_percent "$battery_raw") || battery_level=''
        fi
        if battery_raw=$(lipc-get-prop com.lab126.powerd isCharging 2>/dev/null); then
            case "$battery_raw" in
                1) battery_charging=true ;;
                0) battery_charging=false ;;
            esac
        fi
    fi
    for battery_supply in "${BATTERY_SYSFS_DIR:-/sys/class/power_supply}"/*; do
        [ -r "$battery_supply/capacity" ] || continue
        if [ -z "$battery_level" ]; then
            battery_raw=$(cat "$battery_supply/capacity" 2>/dev/null)
            battery_level=$(battery_percent "$battery_raw") || battery_level=''
        fi
        if [ "$battery_charging" = null ] && [ -r "$battery_supply/status" ]; then
            battery_raw=$(cat "$battery_supply/status" 2>/dev/null)
            case "$battery_raw" in
                Charging) battery_charging=true ;;
                Discharging|Full|'Not charging') battery_charging=false ;;
            esac
        fi
        [ -z "$battery_level" ] || break
    done
    [ -n "$battery_level" ] || return 1
    printf '{"percent":%s,"charging":%s}\n' "$battery_level" "$battery_charging"
}
