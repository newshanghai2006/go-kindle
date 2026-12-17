import io
import json
import tempfile
import threading
import unittest
from datetime import datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from PIL import Image

from dashboard.config import DEFAULTS, ConfigStore, validate
from dashboard.render import battery_label, render
from dashboard.server import Dashboard, make_handler
from dashboard.weather import WeatherClient, demo_weather, normalize

NOW = datetime(2026, 12, 14, 18, 9, tzinfo=ZoneInfo("Asia/Shanghai"))


class ConfigTests(unittest.TestCase):
    def test_defaults_and_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested/config.json"
            store = ConfigStore(path)
            self.assertEqual(store.snapshot()["location"], "上海 · 静安区")
            store.update({"footer": "你好，墨水屏"})
            self.assertEqual(ConfigStore(path).snapshot()["footer"], "你好，墨水屏")
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                store.update({"latitude": 91})
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(store.snapshot()["latitude"], DEFAULTS["latitude"])

    def test_reject_invalid_settings(self):
        cases = [{"latitude": float("nan")}, {"longitude": float("inf")},
                 {"refresh_seconds": True}, {"refresh_seconds": 0},
                 {"width": "600"}, {"rotation": 45}, {"timezone": "invalid/zone"},
                 {"timezone": "../localtime"}, {"countdown_date": "2026-02-30"},
                 {"show_lunar": "false"}, {"location": " "}, {"unknown": 1}, []]
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                validate(case)


class RenderTests(unittest.TestCase):
    def test_battery_footer_uses_real_values_or_unknown(self):
        self.assertEqual(battery_label(None), "电量 --")
        self.assertEqual(battery_label({"percent": 78, "charging": False}), "电量 78%")
        self.assertEqual(battery_label({"percent": 0, "charging": True}), "充电 0%")
        self.assertEqual(battery_label({"percent": 78, "stale": True}), "电量 --")
        weather = demo_weather(NOW)
        baseline = Image.open(io.BytesIO(render(DEFAULTS, weather, NOW)))
        reported = Image.open(io.BytesIO(render(DEFAULTS, weather, NOW, {"percent": 78, "charging": True})))
        self.assertEqual(baseline.crop((0, 0, 600, 766)).tobytes(), reported.crop((0, 0, 600, 766)).tobytes())
        self.assertNotEqual(baseline.crop((478, 766, 570, 800)).tobytes(), reported.crop((478, 766, 570, 800)).tobytes())

    def test_kindle_output_is_binary_grayscale(self):
        png = render(DEFAULTS, demo_weather(NOW), NOW)
        with Image.open(io.BytesIO(png)) as image:
            self.assertEqual(image.size, (600, 800))
            self.assertEqual(image.mode, "L")
            self.assertEqual(set(image.tobytes()), {0, 255})
        self.assertLess(len(png), 100000)

    def test_new_gray_templates_render_with_weather_and_offline_data(self):
        weather = demo_weather(NOW)
        for template in ("family_grid", "thermo", "timeline", "paper"):
            with self.subTest(template=template):
                config = validate({"template": template, "message": "第一行\n第二行"})
                png = render(config, weather, NOW, {"percent": 64, "charging": False})
                with Image.open(io.BytesIO(png)) as image:
                    self.assertEqual(image.size, (600, 800))
                    self.assertEqual(image.mode, "L")
                    self.assertGreater(len(set(image.tobytes())), 2)
                offline = render(config, {"data": None}, NOW)
                self.assertTrue(offline.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_offline_rotation_customization_and_six_week_month(self):
        now = NOW.replace(year=2026, month=3, day=31)
        variants = [
            {"rotation": 90}, {"show_weather": False, "show_lunar": False,
                              "show_almanac": False, "show_year_progress": False,
                              "message": "第一行\n第二行\n" + "长寄语" * 20},
            {"width": 300, "height": 400, "countdown_date": "2020-01-01"},
        ]
        for settings in variants:
            config = validate(settings)
            png = render(config, {"data": None, "stale": True}, now)
            with Image.open(io.BytesIO(png)) as image:
                expected = (800, 600) if settings.get("rotation") == 90 else (config["width"], config["height"])
                self.assertEqual(image.size, expected)


class WeatherTests(unittest.TestCase):
    def test_outage_preserves_cache_and_location_does_not_leak(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            cache = {"key": [DEFAULTS["latitude"], DEFAULTS["longitude"], DEFAULTS["timezone"]],
                     "fetched_at": 1, "data": demo_weather(NOW)["data"]}
            path.write_text(json.dumps(cache), "utf-8")
            client = WeatherClient(path)
            with patch("dashboard.weather.urlopen", side_effect=OSError("offline")) as fetch:
                result = client.get(DEFAULTS, NOW)
                self.assertTrue(result["stale"])
                self.assertEqual(result["data"]["temperature"], 18)
                self.assertEqual(json.loads(path.read_text("utf-8")), cache)
                self.assertIsNone(client.get({**DEFAULTS, "latitude": 0}, NOW)["data"])
                self.assertEqual(fetch.call_count, 1)  # retry is bounded, including location changes

    def test_corrupt_cache_and_malformed_response_are_recoverable(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            path.write_text("broken", "utf-8")
            client = WeatherClient(path)
            with patch("dashboard.weather.urlopen", side_effect=ValueError("bad JSON")):
                self.assertIsNone(client.get(DEFAULTS, NOW)["data"])
            with self.assertRaises((KeyError, ValueError)):
                normalize({}, NOW)
            path.write_text(json.dumps({"key": [31, 121, "Asia/Shanghai"], "data": {"temperature": "broken"}}), "utf-8")
            self.assertIsNone(WeatherClient(path).get(DEFAULTS, NOW, fetch=False)["data"])

    def test_real_response_shape_normalizes_and_persists(self):
        raw = {"current": {"temperature_2m": 18, "relative_humidity_2m": 68,
                           "apparent_temperature": 17, "weather_code": 2,
                           "wind_speed_10m": 9, "time": "2026-12-14T18:00"},
               "daily": {"temperature_2m_max": [21], "temperature_2m_min": [14],
                         "sunset": ["2026-12-14T17:20"]},
               "hourly": {"time": [f"2026-12-14T{hour:02}:00" for hour in range(24)],
                          "temperature_2m": [18] * 24, "precipitation_probability": [10] * 24}}
        value = normalize(raw, NOW)
        self.assertEqual(len(value["hourly"]), 3)
        self.assertEqual(value["hourly"][0]["time"], "2026-12-14T18:00:00+08:00")
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory) / "cache.json"
            with patch("dashboard.weather.urlopen", return_value=io.BytesIO(json.dumps(raw).encode())):
                result = WeatherClient(cache).get(DEFAULTS, NOW)
            self.assertFalse(result["stale"])
            self.assertEqual(result["data"], value)
            self.assertEqual(WeatherClient(cache).get(DEFAULTS, NOW, fetch=False)["data"], value)

    def test_fresh_cache_skips_network(self):
        import time
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            path.write_text(json.dumps({"key": [DEFAULTS["latitude"], DEFAULTS["longitude"], DEFAULTS["timezone"]],
                                        "fetched_at": time.time(), "data": demo_weather(NOW)["data"]}), "utf-8")
            with patch("dashboard.weather.urlopen") as fetch:
                self.assertFalse(WeatherClient(path).get(DEFAULTS, NOW)["stale"])
                fetch.assert_not_called()


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.dashboard = Dashboard(ConfigStore(root / "config.json"), root)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.dashboard, "test-token"))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.directory.cleanup()

    def request(self, path, method="GET", body=None, authenticated=True, headers=None):
        final_headers = {"Content-Type": "application/json"}
        if authenticated:
            final_headers["Authorization"] = "Bearer test-token"
        final_headers.update(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        return urlopen(Request(self.base + path, data=data, method=method, headers=final_headers), timeout=5)

    def test_public_image_health_ui_and_auth(self):
        for path in ("/", "/app.js", "/style.css", "/healthz"):
            with self.request(path, authenticated=False) as response:
                self.assertEqual(response.status, 200)
        with self.request("/dashboard.png", authenticated=False) as response:
            self.assertTrue(response.read().startswith(b"\x89PNG\r\n\x1a\n"))
            etag = response.headers["ETag"]
        with self.assertRaises(HTTPError) as result:
            self.request("/dashboard.png", headers={"If-None-Match": etag})
        self.assertEqual(result.exception.code, 304)
        result.exception.close()
        with self.assertRaises(HTTPError) as result:
            self.request("/api/config", authenticated=False)
        self.assertEqual(result.exception.code, 401)
        result.exception.close()
        with self.request("/api/config") as response:
            self.assertEqual(json.load(response)["width"], 600)

    def test_preview_does_not_replace_the_kindle_image(self):
        draft = {"template": "cards", "message": "第一条\n另起一行", "message_secondary": "第二条"}
        original, _ = self.dashboard.snapshot()
        with self.request("/api/preview", "POST", draft) as response:
            self.assertEqual(response.headers.get_content_type(), "image/png")
            preview = response.read()
        self.assertNotEqual(preview, original)
        self.assertEqual(self.dashboard.config.snapshot()["template"], "classic")
        self.assertEqual(self.dashboard.snapshot()[0], original)
        with self.request("/api/config", "PUT", draft):
            pass
        self.dashboard.update(fetch=False)
        image, status = self.dashboard.snapshot()
        self.assertEqual(status["template"], "cards")
        self.assertNotEqual(image, original)
        with self.request("/api/config") as response:
            saved = json.load(response)
        self.assertEqual({key: saved[key] for key in draft}, draft)

    def test_save_and_bad_or_cross_origin_requests(self):
        with self.request("/api/config", "PUT", {"footer": "测试保存"}) as response:
            self.assertEqual(response.status, 200)
        self.assertTrue(self.dashboard.wake.is_set())
        self.assertEqual(self.dashboard.config.snapshot()["footer"], "测试保存")
        for body, headers, expected in (({"width": -1}, {}, 400),
                                        ({}, {"Origin": "https://evil.example"}, 403),
                                        ({}, {"Content-Type": "text/plain"}, 415)):
            with self.subTest(expected=expected), self.assertRaises(HTTPError) as result:
                self.request("/api/config", "PUT", body, headers=headers)
            self.assertEqual(result.exception.code, expected)
            result.exception.close()
        with self.request("/api/refresh", "POST") as response:
            self.assertEqual(response.status, 202)

    def test_battery_report_updates_image_before_reply_and_expires(self):
        previous, _ = self.dashboard.snapshot()
        with patch("dashboard.server.time.time", return_value=1000):
            with self.request("/api/battery", "POST", {"percent": 78, "charging": True}) as response:
                battery = json.load(response)["battery"]
            current, status = self.dashboard.snapshot()
            self.assertNotEqual(previous, current)
            self.assertEqual(status["battery"], battery)
            self.assertEqual(battery["percent"], 78)
            self.assertTrue(battery["charging"])
            self.assertFalse(battery["stale"])
        with patch("dashboard.server.time.time", return_value=2800):
            self.assertTrue(self.dashboard.battery_snapshot()["stale"])
            self.dashboard.update(fetch=False)
        with self.request("/healthz") as response:
            self.assertTrue(json.load(response)["battery"]["stale"])

    def test_battery_rejects_invalid_or_unauthorized_reports(self):
        with self.assertRaises(HTTPError) as result:
            self.request("/api/battery", "POST", {"percent": 78}, authenticated=False)
        self.assertEqual(result.exception.code, 401)
        result.exception.close()
        for body in ({"percent": -1}, {"percent": 101}, {"percent": True},
                     {"percent": "78"}, {"percent": 78, "charging": 1},
                     {"percent": 78, "unknown": 1}, {}, []):
            with self.subTest(body=body), self.assertRaises(HTTPError) as result:
                self.request("/api/battery", "POST", body)
            self.assertEqual(result.exception.code, 400)
            result.exception.close()
        self.assertIsNone(self.dashboard.battery_snapshot())

    def test_zero_percent_and_unknown_charging_are_valid(self):
        with self.request("/api/battery", "POST", {"percent": 0}) as response:
            battery = json.load(response)["battery"]
        self.assertEqual(battery["percent"], 0)
        self.assertIsNone(battery["charging"])


if __name__ == "__main__":
    unittest.main()
