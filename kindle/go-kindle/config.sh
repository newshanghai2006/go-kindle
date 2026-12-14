# Copy the whole go-kindle folder to /mnt/us/extensions/go-kindle/.
# Use the LAN IP of your server; localhost here would mean the Kindle itself.
DASHBOARD_URL='http://192.168.1.100:8092/dashboard.png'
REFRESH_SECONDS=300
# 1: clear the screen before each successful display (less ghosting, more flash).
FULL_CLEAR=1
# Match DASHBOARD_ADMIN_TOKEN on the server; leave empty when unset.
ADMIN_TOKEN=''
# Leave empty to derive /api/battery from DASHBOARD_URL.
BATTERY_URL=''
