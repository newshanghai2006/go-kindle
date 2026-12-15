from __future__ import annotations

import json
import logging
import math
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import atomic_write

LOG = logging.getLogger(__name__)
ENDPOINT = "https://api.open-meteo.com/v1/forecast"


def valid_data(data) -> bool:
    def number(value):
        return type(value) in (int, float) and math.isfinite(value)

    try:
        if not isinstance(data, dict) or not all(number(data[key]) for key in
                ("temperature", "humidity", "feels_like", "code", "wind")):
            return False
        if not all(data[key] is None or number(data[key]) for key in ("high", "low")):
            return False
        datetime.fromisoformat(data["observed_at"])
        if data["sunset"] is not None:
            datetime.fromisoformat(data["sunset"])
        if not isinstance(data["hourly"], list):
            return False
        for point in data["hourly"]:
            if datetime.fromisoformat(point["time"]).tzinfo is None:
                return False
            if not number(point["temperature"]) or not (point["rain"] is None or number(point["rain"])):
                return False
        days = data.get("daily", [])
        if not isinstance(days, list) or len(days) > 7:
            return False
        for day in days:
            date.fromisoformat(day["date"])
            if any(day[key] is not None and not number(day[key]) for key in ("high", "low", "code")):
                return False
        return True
    except (KeyError, ValueError, TypeError, OverflowError):
        return False


def weather_name(code: int) -> str:
    if code == 0:
        return "晴"
    if code in (1, 2, 3):
        return "少云" if code == 1 else "多云" if code == 2 else "阴"
    if code in (45, 48):
        return "有雾"
    if code in (51, 53, 55, 56, 57):
        return "毛毛雨"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "有雨"
    if code in (71, 73, 75, 77, 85, 86):
        return "有雪"
    if code in (95, 96, 99):
        return "雷雨"
    return "未知"


def normalize(raw: dict, now: datetime) -> dict:
    current, daily, hourly = raw["current"], raw["daily"], raw["hourly"]
    points = []
    for index, stamp in enumerate(hourly["time"]):
        moment = datetime.fromisoformat(stamp).replace(tzinfo=now.tzinfo)
        if moment < now.replace(minute=0, second=0, microsecond=0):
            continue
        if len(points) == 8:
            break
        if points and (moment - datetime.fromisoformat(points[-1]["time"])).total_seconds() < 7200:
            continue
        temperature = hourly["temperature_2m"][index]
        chance = hourly["precipitation_probability"][index]
        if temperature is None:
            continue
        points.append({"time": moment.isoformat(), "temperature": temperature, "rain": chance})
    required = ("temperature_2m", "relative_humidity_2m", "apparent_temperature", "weather_code", "wind_speed_10m")
    if any(not isinstance(current.get(key), (int, float)) or not math.isfinite(current[key]) for key in required):
        raise ValueError("天气服务缺少有效的当前天气")
    return {
        "temperature": current["temperature_2m"], "humidity": current["relative_humidity_2m"],
        "feels_like": current["apparent_temperature"], "code": current["weather_code"],
        "wind": current["wind_speed_10m"], "high": daily["temperature_2m_max"][0],
        "low": daily["temperature_2m_min"][0], "sunset": daily["sunset"][0],
        "observed_at": current["time"], "hourly": points,
        "daily": [
            {"date": stamp, "high": high, "low": low, "code": code}
            for stamp, high, low, code in zip(
                daily.get("time", []), daily["temperature_2m_max"], daily["temperature_2m_min"],
                daily.get("weather_code", []),
            )
        ],
    }


class WeatherClient:
    """One worker owns the client; cache keys include coordinates and timezone."""

    def __init__(self, cache_path: Path):
        self.path = cache_path
        self.cache = {}
        self.retry_after = 0.0
        try:
            self.cache = json.loads(cache_path.read_text("utf-8"))
            if (not isinstance(self.cache, dict) or not isinstance(self.cache.get("key"), list)
                    or len(self.cache["key"]) != 3
                    or type(self.cache.get("fetched_at")) not in (int, float)
                    or not math.isfinite(self.cache["fetched_at"])
                    or not valid_data(self.cache.get("data"))):
                self.cache = {}
        except (OSError, ValueError):
            pass

    def get(self, config: dict, now: datetime, fetch: bool = True) -> dict:
        key = [config["latitude"], config["longitude"], config["timezone"]]
        same = self.cache.get("key") == key
        age = time.time() - self.cache.get("fetched_at", 0) if same else float("inf")
        ttl = config["weather_refresh_minutes"] * 60
        error = None
        needs_week = config.get("template", "classic") != "classic" and not (self.cache.get("data") or {}).get("daily")
        if fetch and (age >= ttl or needs_week) and time.monotonic() >= self.retry_after:
            params = {
                "latitude": key[0], "longitude": key[1], "timezone": key[2], "forecast_days": 7,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "hourly": "temperature_2m,precipitation_probability",
                "daily": "temperature_2m_max,temperature_2m_min,sunset,weather_code", "wind_speed_unit": "kmh",
            }
            try:
                request = Request(ENDPOINT + "?" + urlencode(params), headers={"User-Agent": "go-kindle/0.1"})
                with urlopen(request, timeout=12) as response:
                    raw = json.load(response)
                value = normalize(raw, now)
                if not valid_data(value):
                    raise ValueError("天气服务返回了无效数据")
                new_cache = {"key": key, "fetched_at": time.time(), "data": value}
                atomic_write(self.path, json.dumps(new_cache, ensure_ascii=False).encode())
                self.cache = new_cache
                self.retry_after = 0
                same, age = True, 0
            except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
                LOG.warning("天气获取失败，将使用缓存: %s", exc)
                error = str(exc)
                self.retry_after = time.monotonic() + 60
        data = self.cache.get("data") if same else None
        return {"data": data, "stale": age >= ttl, "error": error,
                "fetched_at": self.cache.get("fetched_at") if same else None, "demo": False}


def demo_weather(now: datetime) -> dict:
    start = now.replace(minute=0, second=0, microsecond=0)
    return {"data": {
        "temperature": 18, "humidity": 68, "feels_like": 17, "code": 2, "wind": 9,
        "high": 21, "low": 14, "sunset": now.replace(hour=17, minute=20).isoformat(),
        "observed_at": now.isoformat(),
        "daily": [{"date": (now.date() + timedelta(days=i)).isoformat(), "high": high, "low": low, "code": code}
                  for i, (high, low, code) in enumerate([(21, 14, 2), (19, 12, 3), (17, 11, 61),
                                                       (18, 10, 0), (21, 13, 1), (22, 14, 2), (23, 15, 0)])],
        "hourly": [{"time": (start + timedelta(hours=i * 2)).isoformat(),
                    "temperature": temperature, "rain": rain}
                   for i, (temperature, rain) in enumerate(zip([18, 17, 16, 15, 14, 15, 17, 19], [60, 35, 15, 5, 5, 10, 15, 20]))],
    }, "stale": False, "error": None, "fetched_at": now.timestamp(), "demo": True}
