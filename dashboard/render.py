from __future__ import annotations

import calendar
import io
import math
import os
from datetime import date, datetime
from pathlib import Path

from lunar_python import Solar
from PIL import Image, ImageDraw, ImageFont

from .grayscale_layouts import GRAYSCALE_LAYOUTS
from .layouts import draw_note_layout
from .original_layouts import ORIGINAL_LAYOUTS
from .weather import weather_name

PROJECT_ROOT = Path(__file__).resolve().parent.parent

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "/System/Library/Fonts/PingFang.ttc",
)


def find_font(configured: str = "") -> str:
    candidates = [configured] if configured else []
    candidates += [os.environ.get("DASHBOARD_FONT", ""), "font.ttf", *FONT_CANDIDATES]
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate).expanduser()
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        if path.is_file():
            return str(path)
    raise RuntimeError("未找到中文字体。安装 fonts-wqy-microhei 或设置 font_path / DASHBOARD_FONT。")


class Canvas:
    def __init__(self, font_path: str):
        self.image = Image.new("L", (600, 800), 255)
        self.draw = ImageDraw.Draw(self.image)
        self.font_path = font_path
        self.fonts = {}

    def font(self, size: int):
        if size not in self.fonts:
            self.fonts[size] = ImageFont.truetype(self.font_path, size)
        return self.fonts[size]

    def text(self, x, y, text, size=18, fill=0, max_width=None, anchor="lt"):
        text = " ".join(str(text).splitlines())
        font = self.font(size)
        if max_width:
            while size > 10 and self.draw.textlength(text, font=font) > max_width:
                size -= 1
                font = self.font(size)
            while text and self.draw.textlength(text, font=font) > max_width:
                text = text[:-2] + "…" if len(text) > 1 else ""
        self.draw.text((x, y), text, font=font, fill=fill, anchor=anchor)

    def rule(self, y, x1=32, x2=568, width=2):
        self.draw.line((x1, y, x2, y), fill=0, width=width)

    def section(self, label, y):
        self.text(32, y, label, 20)
        self.rule(y + 10, 88)


def moon(canvas: Canvas, cx: int, cy: int, day: int):
    # A schematic lunar-day phase: new moon dark, full moon light.
    radius = 30
    phase = (day - 1) / 29.53059
    ellipse = (cx - radius, cy - radius, cx + radius, cy + radius)
    canvas.draw.ellipse(ellipse, fill=0)
    factor = math.cos(2 * math.pi * phase)
    for y in range(-radius, radius + 1):
        edge = math.sqrt(max(0, radius * radius - y * y))
        if phase <= 0.5:
            left, right = factor * edge, edge
        else:
            left, right = -edge, -factor * edge
        if right > left:
            canvas.draw.line((cx + left, cy + y, cx + right, cy + y), fill=255)
    canvas.draw.ellipse(ellipse, outline=0, width=2)


def weather_icon(canvas: Canvas, x: int, y: int, code: int):
    draw = canvas.draw
    if code <= 2:
        draw.ellipse((x + 15, y, x + 43, y + 28), outline=0, width=3)
        for i in range(8):
            angle = math.pi * i / 4
            draw.line((x + 29 + 19 * math.cos(angle), y + 14 + 19 * math.sin(angle),
                       x + 29 + 24 * math.cos(angle), y + 14 + 24 * math.sin(angle)), fill=0, width=2)
        if code == 0:
            return
    draw.ellipse((x + 3, y + 22, x + 31, y + 48), fill=255, outline=0, width=3)
    draw.ellipse((x + 20, y + 10, x + 50, y + 46), fill=255, outline=0, width=3)
    draw.ellipse((x + 38, y + 24, x + 59, y + 48), fill=255, outline=0, width=3)
    draw.rectangle((x + 6, y + 35, x + 55, y + 48), fill=255)
    draw.line((x + 5, y + 48, x + 57, y + 48), fill=0, width=3)
    if code >= 51:
        for dx in (13, 30, 47):
            draw.line((x + dx, y + 55, x + dx - 4, y + 63), fill=0, width=2)


def draw_weather(c: Canvas, weather: dict, now: datetime):
    c.section("天气", 213)
    data = weather.get("data")
    if not data:
        c.text(32, 260, "天气暂不可用", 32)
        c.text(32, 312, "联网后会自动更新；日期与农历仍可使用。", 17, max_width=530)
        c.rule(421, width=1)
        banner = "等待天气服务 · 请检查服务器网络"
    else:
        weather_icon(c, 40, 249, data["code"])
        c.text(108, 242, f'{data["temperature"]:.0f}°', 58, max_width=116)
        c.text(230, 248, weather_name(data["code"]), 30)
        hi, low = data.get("high"), data.get("low")
        c.text(232, 288, f'{hi:.0f}° / {low:.0f}°' if hi is not None and low is not None else "最高 / 最低 --", 16)
        c.text(386, 248, f'湿度 {data["humidity"]:.0f}%', 15)
        c.text(479, 248, f'风 {data["wind"]:.0f} km/h', 14, max_width=88)
        c.text(386, 283, f'体感 {data["feels_like"]:.0f}°', 15)
        sunset = data.get("sunset")
        c.text(479, 283, "日落 " + (sunset[11:16] if sunset else "--:--"), 14)
        points = [p for p in data["hourly"] if datetime.fromisoformat(p["time"]) >= now.replace(minute=0, second=0, microsecond=0)]
        temperatures = [p["temperature"] for p in points]
        low_t, high_t = (min(temperatures), max(temperatures)) if temperatures else (0, 1)
        positions = []
        for i, point in enumerate(points):
            x = 54 + i * 484 / max(1, len(points) - 1)
            y = 356 - (point["temperature"] - low_t) / max(4, high_t - low_t) * 26
            positions.append((x, y))
            c.text(x - 17, y - 23, f'{point["temperature"]:.0f}°', 13)
            rain = point.get("rain")
            if rain is not None:
                top = 421 - max(0, min(100, rain)) * 0.45
                c.draw.rectangle((x - 9, top, x + 9, 421), fill=0)
                if rain >= 30:
                    c.text(x - 13, top - 16, f"{rain:.0f}%", 11)
            c.text(x - 16, 433, datetime.fromisoformat(point["time"]).strftime("%H时"), 13)
        if len(positions) > 1:
            c.draw.line(positions, fill=0, width=2)
        for x, y in positions:
            c.draw.rectangle((x - 2, y - 2, x + 2, y + 2), fill=255, outline=0)
        c.rule(422, width=1)
        rainy = [p for p in points if (p.get("rain") or 0) >= 40]
        if rainy:
            first = datetime.fromisoformat(rainy[0]["time"]).strftime("%H时")
            banner = f'{first}起有降雨可能，最高 {max(p["rain"] for p in rainy):.0f}% · 记得带伞'
        else:
            banner = "未来时段降雨概率较低 · 出门留意天气变化" if points else "缓存预报已过期 · 等待联网更新"
        if weather.get("demo"):
            banner = "演示数据 · " + banner
        elif weather.get("stale"):
            stamp = data.get("observed_at", "").replace("T", " ")[:16]
            banner = f"天气缓存 {stamp} · 等待联网更新"
    c.draw.rectangle((32, 469, 568, 508), fill=0)
    c.text(43, 481, banner, 17, fill=255, max_width=514)


def draw_calendar(c: Canvas, now: datetime):
    x, y, cell = 425, 561, 20
    for i, label in enumerate("一二三四五六日"):
        c.text(x + i * cell, y, label, 12)
    for row, week in enumerate(calendar.monthcalendar(now.year, now.month)):
        for column, day in enumerate(week):
            if day:
                px, py = x + column * cell, y + 19 + row * 15
                if day == now.day:
                    c.draw.ellipse((px - 2, py - 2, px + 16, py + 15), fill=0)
                c.text(px, py, str(day), 12, fill=255 if day == now.day else 0)


def battery_label(battery: dict | None) -> str:
    if not battery or battery.get("stale"):
        return "电量 --"
    prefix = "充电" if battery.get("charging") else "电量"
    return f'{prefix} {battery["percent"]}%'


def draw_classic(c, config, weather, now, lunar):
    c.text(32, 28, now.strftime("%Y年%m月%d日"), 18)
    c.text(316, 29, "星期" + "一二三四五六日"[now.weekday()] + " · " + config["location"], 17, max_width=252)
    c.rule(55, width=3)
    c.rule(61, width=1)
    c.text(30, 89, now.strftime("%H:%M"), 108, max_width=360)
    if config["show_lunar"]:
        moon(c, 433, 123, lunar.getDay())
        c.text(399, 163, "农历月相", 14)
        c.text(495, 89, lunar.getMonthInChinese() + "月", 24, max_width=72)
        c.text(495, 127, lunar.getDayInChinese(), 24, max_width=72)
        c.text(489, 169, lunar.getYearInGanZhi() + lunar.getYearShengXiao() + "年", 13, max_width=80)
    else:
        c.text(405, 105, "此刻", 28)
        c.text(405, 151, "心有从容", 20)
    if config["show_weather"]:
        draw_weather(c, weather, now)
    else:
        c.section("寄语", 213)
        message = config["message"]
        # Wrap long notes instead of shrinking all of them to a single line.
        lines, current = [], ""
        for char in message.replace("\r\n", "\n").replace("\r", "\n"):
            if char == "\n":
                lines.append(current)
                current = ""
                continue
            if c.draw.textlength(current + char, font=c.font(29)) > 490:
                lines.append(current)
                current = ""
            current += char
        lines.append(current)
        for i, line in enumerate(lines[:5]):
            c.text(48, 270 + i * 40, line, 29)
        c.rule(508)
    c.section("今日", 535)
    if config["show_almanac"]:
        for y, label, entries in ((565, "宜", lunar.getDayYi()), (604, "忌", lunar.getDayJi())):
            c.draw.rectangle((33, y, 60, y + 29), fill=0 if label == "宜" else 255, outline=0)
            c.text(36, y + 3, label, 22, fill=255 if label == "宜" else 0)
            c.text(73, y + 4, " ".join(entries[:4]), 20, max_width=231)
        next_term = lunar.getNextJieQi(True)
        term_date = date.fromisoformat(next_term.getSolar().toYmd())
        c.text(32, 647, f'下个节气 · {next_term.getName()}  {(term_date - now.date()).days}天后', 14, max_width=277)
    else:
        c.text(34, 574, config["message"], 22, max_width=268)
        c.text(34, 624, "认真过好每一天", 16)
    c.draw.line((315, 560, 315, 662), fill=0, width=1)
    target = date.fromisoformat(config["countdown_date"]) if config["countdown_date"] else date(now.year + 1, 1, 1)
    days = (target - now.date()).days
    c.text(329, 567, config["countdown_title"], 15, max_width=83)
    c.text(329, 596, str(abs(days)), 37, max_width=68)
    c.text(329, 645, "天后" if days >= 0 else "天前", 13)
    draw_calendar(c, now)
    if config["show_year_progress"]:
        c.text(32, 685, "今年", 20)
        c.rule(695, 88, 360)
        start, end = date(now.year, 1, 1), date(now.year + 1, 1, 1)
        elapsed, total = (now.date() - start).days, (end - start).days
        remaining = (end - now.date()).days
        c.text(33, 728, "还剩", 17)
        c.text(75, 713, str(remaining), 39)
        c.text(154, 734, "天", 15)
        c.text(375, 690, f"已过 {elapsed / total:.1%}", 13)
        for month in range(1, 13):
            x = 264 + (month - 1) * 25
            left = date(now.year, month, 1)
            right = date(now.year + (month == 12), 1 if month == 12 else month + 1, 1)
            fraction = max(0, min(1, (now.date() - left).days / (right - left).days))
            c.draw.rectangle((x, 718, x + 22, 734), outline=0)
            if fraction > 0:
                c.draw.rectangle((x, 718, x + int(22 * fraction), 734), fill=0)
            c.text(x + 5, 743, str(month), 10)
    else:
        c.section("心语", 685)
        c.text(33, 725, config["message"], 22, max_width=532)


def render(config: dict, weather: dict, now: datetime, battery: dict | None = None) -> bytes:
    c = Canvas(find_font(config["font_path"]))
    lunar = Solar.fromYmd(now.year, now.month, now.day).getLunar()
    template = config.get("template", "classic")
    if template == "classic":
        draw_classic(c, config, weather, now, lunar)
    elif template in GRAYSCALE_LAYOUTS:
        GRAYSCALE_LAYOUTS[template](c, config, weather, now, lunar, battery_label(battery))
    elif template in ORIGINAL_LAYOUTS:
        ORIGINAL_LAYOUTS[template](c, config, weather, now, lunar, battery, battery_label(battery))
    else:
        draw_note_layout(c, config, weather, now, lunar, battery, battery_label(battery))
    c.rule(766, width=1)
    status = "演示数据" if weather.get("demo") else "缓存天气" if weather.get("stale") and weather.get("data") else "Open-Meteo"
    if not config["show_weather"]:
        status = "本地日历"
    elif not weather.get("data"):
        status = "天气离线"
    c.text(32, 780, f'更新 {now:%H:%M} · {status}', 11, max_width=235)
    c.text(285, 779, config["footer"], 12, max_width=176)
    if template == "classic":
        c.text(478, 779, battery_label(battery), 12, max_width=90)
    else:
        c.text(568, 779, config["location"], 12, max_width=100, anchor="rt")
    image = c.image.resize((config["width"], config["height"]), Image.Resampling.LANCZOS)
    if config["rotation"]:
        image = image.rotate(-config["rotation"], expand=True)
    # Keep the PNG in 8-bit grayscale mode for eips. New layouts use 16
    # evenly spaced levels, and the earlier layouts retain their binary output.
    if template in GRAYSCALE_LAYOUTS:
        image = image.point([round(value / 17) * 17 for value in range(256)])
    else:
        image = image.point(lambda value: 255 if value >= 160 else 0)
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()
