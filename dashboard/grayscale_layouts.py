import calendar
from datetime import datetime

from .layouts import forecast_days, lunar_line, notes, temperatures, weather_icon
from .original_layouts import WEEK, date_line
from .weather import weather_name


def gradient(c, top, bottom, start, end):
    for y in range(top, bottom):
        tone = round(start + (end - start) * (y - top) / (bottom - top - 1))
        c.draw.line((0, y, 599, y), fill=tone)


def note_panel(c, x, y, right, bottom, message, *, dark=False):
    background, foreground, divider = (34, 255, 119) if dark else (238, 0, 170)
    c.draw.rounded_rectangle((x, y, right, bottom), radius=12, fill=background)
    c.text(x + 18, y + 14, "留言", 23, fill=foreground)
    c.draw.line((x + 18, y + 46, right - 18, y + 46), fill=divider)
    notes(c, (x + 3, y + 55, right - 3, bottom - 12), message, size=47, inverted=dark, heading=False)


def forecast_tiles(c, weather, now, y, count, *, dark=False):
    gap = 8
    width = (536 - (count - 1) * gap) // count
    for index, (day, item) in enumerate(forecast_days(weather, now)[:count]):
        x = 32 + index * (width + gap)
        center = x + width / 2
        if dark:
            tone = 68 if index == 0 else 34
            foreground = 255
        else:
            tone = 187 if index == 0 else 238
            foreground = 0
        c.draw.rounded_rectangle((x, y, x + width, y + 118), radius=10, fill=tone)
        weekday = "今天" if index == 0 else "周" + WEEK[day.weekday()]
        c.text(center, y + 12, weekday, 20, fill=foreground, anchor="mt")
        weather_icon(c, center - 22, y + 39, item.get("code"), 44, background=tone, foreground=foreground)
        c.text(center, y + 92, temperatures(item), 19, fill=foreground, max_width=width - 8, anchor="mt")


def mist(c, config, weather, now, lunar, power):
    gradient(c, 0, 410, 170, 255)
    c.text(32, 30, date_line(now), 23, max_width=370)
    c.text(568, 33, power, 19, anchor="rt")
    c.draw.ellipse((229, 93, 371, 235), fill=238)
    c.text(300, 171, now.strftime("%H:%M"), 139, max_width=535, anchor="mt")
    if config["show_lunar"]:
        c.text(300, 298, lunar_line(lunar), 25, anchor="mt")
    c.text(300, 346, config["location"], 20, max_width=475, anchor="mt")
    if config["show_weather"]:
        forecast_tiles(c, weather, now, 398, 5)
        note_top = 548
    else:
        note_top = 406
    note_panel(c, 32, note_top, 568, 746, config["message"])


def temperature_range(c, weather, now):
    rows = forecast_days(weather, now)
    values = [value for _, item in rows for value in (item.get("low"), item.get("high")) if value is not None]
    minimum = min(values, default=0)
    span = max(1, max(values, default=0) - minimum)
    for index, (day, item) in enumerate(rows):
        y = 263 + 40 * index
        background = 204 if index == 0 else 238 if index % 2 == 0 else 255
        c.draw.rounded_rectangle((32, y, 568, y + 37), radius=6, fill=background)
        c.text(47, y + 9, "今天" if index == 0 else "周" + WEEK[day.weekday()], 19)
        weather_icon(c, 112, y + 3, item.get("code"), 30, background=background)
        low, high = item.get("low"), item.get("high")
        if low is not None and high is not None:
            left, right = (166 + round((value - minimum) * 242 / span) for value in sorted((low, high)))
            c.draw.rounded_rectangle((166, y + 15, 424, y + 23), radius=4, fill=170)
            c.draw.rounded_rectangle((left, y + 12, right + 13, y + 26), radius=7, fill=48 + index * 13)
        c.text(553, y + 9, temperatures(item), 21, max_width=116, anchor="rt")


def weather_band(c, config, weather, now, lunar, power):
    c.draw.rounded_rectangle((32, 27, 568, 202), radius=15, fill=34)
    c.text(52, 45, config["location"], 23, fill=255, max_width=346)
    c.text(548, 49, power, 18, fill=221, anchor="rt")
    c.text(49, 83, now.strftime("%H:%M"), 105, fill=255, max_width=305)
    data = weather.get("data") if config["show_weather"] else None
    if data:
        weather_icon(c, 374, 82, data["code"], 48, background=34, foreground=255)
        c.text(548, 86, f'{data["temperature"]:.0f}°', 52, max_width=117, fill=255, anchor="rt")
        c.text(548, 156, weather_name(data["code"]), 20, fill=221, anchor="rt")
    c.text(32, 218, date_line(now), 20)
    if config["show_lunar"]:
        c.text(568, 220, lunar_line(lunar), 18, max_width=229, anchor="rt")
    if config["show_weather"]:
        temperature_range(c, weather, now)
        note_top = 555
    else:
        note_top = 263
    note_panel(c, 32, note_top, 568, 746, config["message"])


def calendar_tiles(c, config, weather, now, lunar, power):
    c.text(32, 31, f"{now.year} · {now.month}月", 27)
    c.text(568, 35, power, 20, anchor="rt")
    c.draw.rounded_rectangle((32, 88, 224, 374), radius=12, fill=51)
    c.text(128, 129, f"{now.day:02}", 123, max_width=163, fill=255, anchor="mt")
    c.text(128, 270, "星期" + WEEK[now.weekday()], 25, fill=238, anchor="mt")
    if config["show_lunar"]:
        c.text(128, 317, lunar_line(lunar), 19, max_width=165, fill=221, anchor="mt")
    c.draw.rounded_rectangle((238, 88, 568, 374), radius=12, fill=238)
    for column, name in enumerate(WEEK):
        c.text(267 + 45 * column, 112, name, 17, anchor="mt")
    for row, week in enumerate(calendar.Calendar().monthdayscalendar(now.year, now.month)):
        for column, day in enumerate(week):
            if not day:
                continue
            x, y = 267 + 45 * column, 154 + 34 * row
            today = day == now.day
            if today:
                c.draw.rounded_rectangle((x - 16, y - 5, x + 16, y + 22), radius=5, fill=51)
            c.text(x, y, str(day), 18, fill=255 if today else 0, anchor="mt")
    c.text(32, 396, now.strftime("%H:%M"), 78, max_width=274)
    c.text(567, 419, config["location"], 22, max_width=220, anchor="rt")
    if config["show_weather"]:
        forecast_tiles(c, weather, now, 480, 4)
        note_top = 618
    else:
        note_top = 480
    note_panel(c, 32, note_top, 568, 746, config["message"])


def night(c, config, weather, now, lunar, power):
    gradient(c, 0, 757, 17, 68)
    c.text(32, 34, date_line(now), 25, fill=238, max_width=371)
    c.text(568, 38, power, 19, fill=221, anchor="rt")
    for radius, tone in ((152, 68), (122, 85), (93, 102)):
        c.draw.ellipse((300 - radius, 217 - radius, 300 + radius, 217 + radius), outline=tone, width=2)
    c.text(300, 135, now.strftime("%H:%M"), 154, fill=255, max_width=536, anchor="mt")
    if config["show_lunar"]:
        c.text(300, 320, lunar_line(lunar), 23, fill=238, anchor="mt")
    if config["show_weather"]:
        c.text(32, 383, "三日天气", 21, fill=238)
        forecast_tiles(c, weather, now, 419, 3, dark=True)
        note_top = 556
    else:
        note_top = 383
    note_panel(c, 32, note_top, 568, 741, config["message"], dark=True)


GRAYSCALE_LAYOUTS = {
    "mist": mist,
    "weather_band": weather_band,
    "calendar_tiles": calendar_tiles,
    "night": night,
}
