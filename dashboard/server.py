from __future__ import annotations

import hashlib
import hmac
import json
import logging
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .config import TEMPLATES, ConfigStore, atomic_write, validate
from .render import render
from .weather import WeatherClient

LOG = logging.getLogger(__name__)
STATIC = Path(__file__).parent / "static"
TEMPLATE_IMAGES = {f"/templates/{name}.png": STATIC / "templates" / f"{name}.png" for name in TEMPLATES}
PREVIEW_FIELDS = {"template", "message", "message_secondary", "gazette_title"}


class Dashboard:
    def __init__(self, config: ConfigStore, data_dir: Path):
        self.config = config
        self.data_dir = data_dir
        self.weather = WeatherClient(data_dir / "weather-cache.json")
        self.lock = threading.Lock()
        self.render_lock = threading.Lock()
        self.battery = None
        self.wake = threading.Event()
        self.stop = threading.Event()
        self.png = b""
        self.status = {"rendered_at": None, "error": None, "weather_stale": True}
        # Startup always renders without waiting for a network request.
        self.update(fetch=False)

    def update(self, fetch=True):
        with self.render_lock:
            self._update(fetch)

    def battery_snapshot(self):
        with self.lock:
            if self.battery is None:
                return None
            return {**self.battery, "stale": time.time() - self.battery["reported_at"] >= 1800}

    def report_battery(self, report):
        if not isinstance(report, dict) or set(report) - {"percent", "charging"}:
            raise ValueError("电量上报仅支持 percent 和 charging 字段")
        percent = report.get("percent")
        charging = report.get("charging")
        if type(percent) is not int or not 0 <= percent <= 100:
            raise ValueError("percent 必须是 0–100 的整数")
        if charging is not None and type(charging) is not bool:
            raise ValueError("charging 必须是布尔值或 null")
        with self.lock:
            self.battery = {"percent": percent, "charging": charging, "reported_at": time.time()}
        # Complete the render before acknowledging so the next PNG includes it.
        self.update(fetch=False)
        return self.battery_snapshot()

    def _update(self, fetch):
        config = self.config.snapshot()
        now = datetime.now(ZoneInfo(config["timezone"]))
        weather = self.weather.get(config, now, fetch=fetch) if config["show_weather"] else {"data": None}
        png = render(config, weather, now, self.battery_snapshot())
        atomic_write(self.data_dir / "dashboard.png", png)
        with self.lock:
            self.png = png
            self.status = {"rendered_at": now.isoformat(), "error": None,
                           "template": config["template"],
                           "weather_stale": weather.get("stale", False),
                           "weather_available": bool(weather.get("data")),
                           "weather_fetched_at": weather.get("fetched_at"),
                           "weather_error": weather.get("error"),
                           "width": config["height"] if config["rotation"] in (90, 270) else config["width"],
                           "height": config["width"] if config["rotation"] in (90, 270) else config["height"]}

    def preview(self, draft):
        if not isinstance(draft, dict) or set(draft) - PREVIEW_FIELDS:
            raise ValueError("预览只接受模板、报头与留言字段")
        config = validate({**self.config.snapshot(), **draft})
        now = datetime.now(ZoneInfo(config["timezone"]))
        with self.render_lock:
            weather = self.weather.get(config, now, fetch=False) if config["show_weather"] else {"data": None}
        return render(config, weather, now, self.battery_snapshot())

    def run(self):
        while not self.stop.is_set():
            # Clear before work so a configuration update during rendering is retained.
            self.wake.clear()
            try:
                self.update()
            except Exception as exc:
                LOG.exception("生成失败，继续提供上一张图片")
                with self.lock:
                    self.status["error"] = str(exc)
            self.wake.wait(self.config.snapshot()["refresh_seconds"])

    def snapshot(self):
        with self.lock:
            png, status = self.png, dict(self.status)
        return png, {**status, "battery": self.battery_snapshot()}


def make_handler(dashboard: Dashboard, admin_token: str = ""):
    class Handler(BaseHTTPRequestHandler):
        server_version = "go-kindle/0.1"

        def log_message(self, fmt, *args):
            LOG.info("%s %s", self.address_string(), fmt % args)

        def reply(self, status, body=b"", mime="application/json; charset=utf-8", headers=None):
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def json_reply(self, status, data):
            self.reply(status, json.dumps(data, ensure_ascii=False, allow_nan=False).encode())

        def authorized(self):
            if admin_token and not hmac.compare_digest(self.headers.get("Authorization", "").encode("utf-8"), ("Bearer " + admin_token).encode("utf-8")):
                self.json_reply(401, {"error": "请输入正确的管理令牌"})
                return False
            return True

        def same_origin(self):
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                self.json_reply(403, {"error": "拒绝跨站修改配置"})
                return False
            return True

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in ("/", "/app.js", "/style.css", "/favicon.ico"):
                filename, mime = {"/": ("index.html", "text/html; charset=utf-8"),
                                  "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                                  "/style.css": ("style.css", "text/css; charset=utf-8"),
                                  "/favicon.ico": ("favicon.ico", "image/vnd.microsoft.icon")}[path]
                self.reply(200, (STATIC / filename).read_bytes(), mime)
            elif path in TEMPLATE_IMAGES:
                self.reply(200, TEMPLATE_IMAGES[path].read_bytes(), "image/png")
            elif path == "/dashboard.png":
                png, _ = dashboard.snapshot()
                etag = '"' + hashlib.sha256(png).hexdigest() + '"'
                if self.headers.get("If-None-Match") == etag:
                    self.reply(304, headers={"ETag": etag})
                else:
                    self.reply(200, png, "image/png", {"ETag": etag})
            elif path == "/healthz":
                png, status = dashboard.snapshot()
                self.json_reply(200 if png and not status["error"] else 503,
                                {"ok": bool(png) and not status["error"], **status})
            elif path == "/api/config":
                if self.authorized():
                    self.json_reply(200, dashboard.config.snapshot())
            else:
                self.json_reply(404, {"error": "不存在的路径"})

        def do_PUT(self):
            if urlsplit(self.path).path != "/api/config":
                return self.json_reply(404, {"error": "不存在的路径"})
            if not self.authorized() or not self.same_origin():
                return
            if self.headers.get_content_type() != "application/json":
                return self.json_reply(415, {"error": "请发送 application/json"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size < 1 or size > 16384:
                    return self.json_reply(413, {"error": "配置内容应为 1–16384 字节"})
                patch = json.loads(self.rfile.read(size))
                config = dashboard.config.update(patch)
                dashboard.wake.set()
                self.json_reply(200, {"config": config, "message": "已保存，画面正在更新"})
            except (ValueError, UnicodeDecodeError) as exc:
                self.json_reply(400, {"error": str(exc)})
            except OSError:
                LOG.exception("配置保存失败")
                self.json_reply(500, {"error": "配置写入失败，请检查目录权限"})

        def do_POST(self):
            path = urlsplit(self.path).path
            if path not in ("/api/refresh", "/api/battery", "/api/preview"):
                return self.json_reply(404, {"error": "不存在的路径"})
            if not self.authorized() or not self.same_origin():
                return
            if path == "/api/refresh":
                dashboard.wake.set()
                return self.json_reply(202, {"message": "刷新已排队"})
            if path == "/api/preview":
                return self.preview_image()
            if self.headers.get_content_type() != "application/json":
                return self.json_reply(415, {"error": "请发送 application/json"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 1024:
                    return self.json_reply(413, {"error": "电量内容应为 1–1024 字节"})
                report = json.loads(self.rfile.read(size))
                battery = dashboard.report_battery(report)
                self.json_reply(200, {"battery": battery})
            except (ValueError, UnicodeDecodeError) as exc:
                self.json_reply(400, {"error": str(exc)})
            except Exception:
                LOG.exception("电量更新失败，保留上一张图片")
                self.json_reply(500, {"error": "电量画面更新失败，请查看服务器日志"})

        def preview_image(self):
            if self.headers.get_content_type() != "application/json":
                return self.json_reply(415, {"error": "请发送 application/json"})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 8192:
                    return self.json_reply(413, {"error": "预览内容应为 1–8192 字节"})
                draft = json.loads(self.rfile.read(size))
                png = dashboard.preview(draft)
            except ValueError as exc:
                return self.json_reply(400, {"error": str(exc)})
            except (OSError, RuntimeError):
                LOG.exception("预览生成失败")
                return self.json_reply(500, {"error": "预览生成失败，请查看服务器日志"})
            self.reply(200, png, "image/png")

    return Handler


def serve(config_path: Path, data_dir: Path, host: str, port: int, admin_token: str):
    dashboard = Dashboard(ConfigStore(config_path), data_dir)
    server = ThreadingHTTPServer((host, port), make_handler(dashboard, admin_token))
    server.daemon_threads = True
    worker = threading.Thread(target=dashboard.run, name="renderer", daemon=True)
    worker.start()
    LOG.info("设置页面: http://%s:%s/ ; 图片: /dashboard.png", host, port)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        dashboard.stop.set()
        dashboard.wake.set()
        server.server_close()
        worker.join(timeout=15)
