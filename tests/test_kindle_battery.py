import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


SH = shutil.which("sh")
if not SH and Path("C:/Program Files/Git/bin/sh.exe").is_file():
    SH = "C:/Program Files/Git/bin/sh.exe"
HELPER = Path(__file__).resolve().parents[1] / "kindle/go-kindle/battery.sh"
SCRIPT = '''
. "$1"
BATTERY_SYSFS_DIR="$2"
LIPC_LEVEL="$3"
LIPC_CHARGING="$4"
lipc-get-prop() {
    case "$2" in
        battLevel) printf '%s' "$LIPC_LEVEL" ;;
        isCharging) printf '%s' "$LIPC_CHARGING" ;;
    esac
}
read_battery
'''


@unittest.skipUnless(SH, "POSIX shell is required for the Kindle helper tests")
class KindleBatteryTests(unittest.TestCase):
    def read(self, directory, level="unavailable", charging="unavailable"):
        return subprocess.run([SH, "-c", SCRIPT, "battery-test", HELPER.as_posix(),
                               Path(directory).as_posix(), level, charging],
                              capture_output=True, text=True, timeout=20)

    def test_lipc_percent_charging_and_leading_zeroes(self):
        with tempfile.TemporaryDirectory() as directory:
            for raw, expected in (("078%\n", 78), ("0", 0), ("100", 100)):
                with self.subTest(raw=raw):
                    result = self.read(directory, raw, "1")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(json.loads(result.stdout), {"percent": expected, "charging": True})
            result = self.read(directory, "78", "unknown")
            self.assertEqual(json.loads(result.stdout), {"percent": 78, "charging": None})

    def test_sysfs_fallback_when_lipc_is_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            supply = Path(directory) / "battery"
            supply.mkdir()
            (supply / "capacity").write_text("005\n", encoding="ascii")
            (supply / "status").write_text("Charging\n", encoding="ascii")
            result = self.read(directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), {"percent": 5, "charging": True})

    def test_invalid_readings_do_not_become_fictitious_battery_values(self):
        with tempfile.TemporaryDirectory() as directory:
            for raw in ("", "-1", "101", "error", "18.5", "999999999999999999"):
                with self.subTest(raw=raw):
                    result = self.read(directory, raw)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
