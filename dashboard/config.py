from __future__ import annotations

import json
import math
import os
import tempfile
import threading
from copy import deepcopy
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TEMPLATES = (
    "classic", "centered", "split", "cards", "focus", "gazette", "dial", "ink",
    "mist", "weather_band", "calendar_tiles", "night",
    "family_grid", "thermo", "timeline", "paper",
)
DEFAULT_GAZETTE_TITLE = "家庭看板"

DEFAULTS = {
    "location": "上海 · 静安区", "latitude": 31.229, "longitude": 121.448,
    "timezone": "Asia/Shanghai", "width": 600, "height": 800, "rotation": 0,
    "refresh_seconds": 300, "weather_refresh_minutes": 30, "font_path": "font.ttf",
    "show_weather": True, "show_lunar": True, "show_almanac": True,
    "show_year_progress": True, "countdown_title": "新年", "countdown_date": "",
    "template": "classic", "gazette_title": DEFAULT_GAZETTE_TITLE,
    "message": "保持好奇，认真生活。", "message_secondary": "",
    "footer": "今日事，今日毕。",
}


def atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(content)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def validate(values: dict) -> dict:
    if not isinstance(values, dict):
        raise ValueError("配置必须是 JSON 对象")
    unknown = set(values) - set(DEFAULTS)
    if unknown:
        raise ValueError("未知配置项: " + ", ".join(sorted(unknown)))
    result = {**DEFAULTS, **values}
    for key, default in DEFAULTS.items():
        value = result[key]
        if isinstance(default, bool):
            if type(value) is not bool:
                raise ValueError(f"{key} 必须是布尔值")
        elif isinstance(default, str):
            if not isinstance(value, str) or len(value) > (512 if key == "font_path" else 120):
                raise ValueError(f"{key} 必须是有效字符串（最多 120 字符，字体路径最多 512）")
            try:
                value.encode("utf-8")
            except UnicodeError:
                raise ValueError(f"{key} 包含无效 Unicode 字符") from None
            if any(ord(char) < 32 and char not in "\n\r\t" for char in value):
                raise ValueError(f"{key} 包含无效控制字符")
        elif isinstance(default, int):
            if type(value) is not int:
                raise ValueError(f"{key} 必须是整数")
        elif type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{key} 必须是有限数字")
    for key, low, high in (("latitude", -90, 90), ("longitude", -180, 180),
                           ("width", 300, 2400), ("height", 400, 3200),
                           ("refresh_seconds", 60, 86400), ("weather_refresh_minutes", 10, 1440)):
        if not low <= result[key] <= high:
            raise ValueError(f"{key} 范围为 {low}–{high}")
    if result["rotation"] not in (0, 90, 180, 270):
        raise ValueError("rotation 只支持 0、90、180、270")
    if result["template"] not in TEMPLATES:
        raise ValueError("不支持此显示模板")
    title = result["gazette_title"].strip()
    if len(title) > 24 or len(title.splitlines()) > 1:
        raise ValueError("报头需为一行，最多 24 个字符")
    result["gazette_title"] = title or DEFAULT_GAZETTE_TITLE
    try:
        ZoneInfo(result["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("无效时区，请使用 Asia/Shanghai 等 IANA 名称") from None
    if result["countdown_date"]:
        try:
            date.fromisoformat(result["countdown_date"])
        except ValueError:
            raise ValueError("倒计时日期格式必须为 YYYY-MM-DD") from None
    if not result["location"].strip():
        raise ValueError("位置名称不能为空")
    return result


class ConfigStore:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.RLock()
        self.values = validate(json.loads(path.read_text("utf-8")) if path.exists() else {})

    def snapshot(self) -> dict:
        with self.lock:
            return deepcopy(self.values)

    def update(self, patch: dict) -> dict:
        with self.lock:
            if not isinstance(patch, dict):
                raise ValueError("配置必须是 JSON 对象")
            values = validate({**self.values, **patch})
            atomic_write(self.path, (json.dumps(values, ensure_ascii=False, indent=2) + "\n").encode())
            self.values = values
            return deepcopy(values)
