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


def _current_weather(weather, visible):
    return (weather.get("data") or {}) if visible else {}


def _temperature_text(data):
    value = data.get("temperature")
    return f"{value:.0f}\N{DEGREE SIGN}" if value is not None else "--"


def _range_text(data):
    high, low = data.get("high"), data.get("low")
    if high is None or low is None:
        return "--/--"
    return f"{high:.0f}\N{DEGREE SIGN}/{low:.0f}\N{DEGREE SIGN}"


def family_grid(c, config, weather, now, lunar, power):
    """A four-card family dashboard with a calm, multi-level gray palette."""
    c.draw.rectangle((0, 0, 599, 800), fill=250)
    c.draw.rounded_rectangle((24, 22, 576, 133), radius=16, fill=48)
    c.text(46, 40, config.get("gazette_title") or "\u5bb6\u5ead\u770b\u677f", 29, fill=255, max_width=300)
    c.text(46, 82, date_line(now), 18, fill=215, max_width=325)
    c.text(548, 40, now.strftime("%H:%M"), 46, fill=255, anchor="rt")
    c.text(548, 96, power, 17, fill=215, anchor="rt")

    cards = ((24, 151, 288, 310), (312, 151, 576, 310),
             (24, 328, 288, 487), (312, 328, 576, 487))
    tones = (218, 238, 232, 248)
    for index, box in enumerate(cards):
        c.draw.rounded_rectangle(box, radius=13, fill=tones[index])
    data = _current_weather(weather, config["show_weather"])
    c.text(43, 169, "\u5f53\u524d\u5929\u6c14", 18, fill=55)
    if data:
        weather_icon(c, 43, 204, data.get("code"), 48, background=218, foreground=35)
        c.text(107, 199, _temperature_text(data), 50, fill=25, max_width=110)
        c.text(43, 267, weather_name(data.get("code")), 19, fill=70, max_width=220)
        c.text(190, 267, _range_text(data), 17, fill=70, max_width=80, anchor="rt")
    else:
        c.text(43, 218, "\u5929\u6c14\u6682\u4e0d\u53ef\u7528", 25, fill=55)
        c.text(43, 263, "\u65e5\u671f\u4e0e\u519c\u5386\u4ecd\u53ef\u7528", 15, fill=80)

    c.text(332, 169, "\u65e5\u5386\u4e0e\u519c\u5386", 18, fill=55)
    c.text(332, 206, f"{now.month:02}/{now.day:02}", 55, fill=30)
    c.text(332, 270, "\u661f\u671f" + "\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u65e5"[now.weekday()], 20, fill=70)
    if config["show_lunar"]:
        c.text(548, 208, lunar_line(lunar), 18, fill=70, max_width=210, anchor="rt")
    c.text(43, 346, "\u672a\u6765\u4e03\u65e5", 18, fill=55)
    if config["show_weather"]:
        for index, (day, item) in enumerate(forecast_days(weather, now)[:4]):
            x = 44 + index * 58
            tone = 92 if index == 0 else 168
            c.draw.ellipse((x + 14, 381, x + 42, 409), fill=tone)
            c.text(x + 28, 354, "今" if index == 0 else "一二三四五六日"[day.weekday()], 15, fill=60, anchor="mt")
            weather_icon(c, x + 4, 382, item.get("code"), 42, background=tones[2], foreground=35)
            c.text(x + 28, 440, temperatures(item), 14, fill=70, anchor="mt")
    else:
        c.text(43, 390, "\u5929\u6c14\u5df2\u5173\u95ed", 24, fill=65)

    c.text(332, 346, "\u4eca\u65e5\u7559\u8a00", 18, fill=55)
    notes(c, (327, 370, 561, 475), config["message"], size=25, heading=False)
    note_panel(c, 24, 510, 576, 746, config["message"])


def thermo(c, config, weather, now, lunar, power):
    """Temperature-led layout using bars and a strong grayscale hierarchy."""
    c.draw.rectangle((0, 0, 599, 800), fill=255)
    c.draw.rectangle((0, 0, 599, 12), fill=48)
    c.text(32, 33, config["location"], 21, max_width=330)
    c.text(568, 37, power, 18, anchor="rt")
    data = _current_weather(weather, config["show_weather"])
    c.text(32, 73, now.strftime("%H:%M"), 61, fill=30)
    if data:
        weather_icon(c, 232, 75, data.get("code"), 58)
        c.text(308, 82, _temperature_text(data), 65, max_width=170)
        c.text(310, 151, weather_name(data.get("code")), 20)
    else:
        c.text(232, 100, "\u7b49\u5f85\u5929\u6c14", 25)
    c.rule(190, width=2)
    c.text(32, 213, "\u6e29\u5ea6\u8d70\u52bf", 21)
    rows = forecast_days(weather, now)[:7] if config["show_weather"] else []
    values = [v for _, item in rows for v in (item.get("low"), item.get("high")) if v is not None]
    minimum, maximum = (min(values), max(values)) if values else (0, 1)
    span = max(1, maximum - minimum)
    for index, (day, item) in enumerate(rows):
        y = 257 + index * 43
        c.text(32, y + 6, "\u4eca\u5929" if index == 0 else "\u5468" + "一二三四五六日"[day.weekday()], 16)
        low, high = item.get("low"), item.get("high")
        left, right = 142, 505
        c.draw.rounded_rectangle((left, y + 12, right, y + 23), radius=5, fill=225)
        if low is not None and high is not None:
            x1 = left + round((low - minimum) / span * (right - left))
            x2 = left + round((high - minimum) / span * (right - left))
            c.draw.rounded_rectangle((x1, y + 8, max(x1 + 10, x2), y + 27), radius=8,
                                     fill=58 if index == 0 else 115)
        weather_icon(c, 98, y - 1, item.get("code"), 28, background=255, foreground=30)
        c.text(558, y + 4, temperatures(item), 17, anchor="rt", max_width=75)
    if not rows:
        c.text(32, 274, "\u65e0\u53ef\u7528\u9884\u62a5\u6570\u636e", 23)
    c.rule(565, width=2)
    if config["show_lunar"]:
        c.text(32, 584, date_line(now), 18)
        c.text(32, 614, lunar_line(lunar), 20)
    c.text(568, 585, "\u7559\u8a00", 18, anchor="rt")
    notes(c, (32, 650, 568, 752), config["message"], size=28, heading=False)


def timeline(c, config, weather, now, lunar, power):
    """A vertical timeline for time, weather events and the daily note."""
    c.draw.rectangle((0, 0, 599, 800), fill=248)
    c.draw.rectangle((0, 0, 599, 122), fill=55)
    c.text(32, 26, "\u4fe1\u606f\u65f6\u95f4\u7ebf", 25, fill=255)
    c.text(568, 29, power, 17, fill=220, anchor="rt")
    c.text(32, 65, now.strftime("%H:%M"), 52, fill=255)
    c.text(278, 82, date_line(now), 19, fill=220, max_width=280)
    c.draw.line((79, 158, 79, 530), fill=100, width=4)
    rows = forecast_days(weather, now)[:6] if config["show_weather"] else []
    for index, (day, item) in enumerate(rows):
        y = 166 + index * 58
        c.draw.ellipse((69, y + 12, 89, y + 32), fill=55 if index == 0 else 170)
        c.text(108, y + 7, "\u4eca\u5929" if index == 0 else "\u5468" + "一二三四五六日"[day.weekday()], 19)
        weather_icon(c, 191, y, item.get("code"), 38)
        c.text(246, y + 7, weather_name(item.get("code")), 18, max_width=120)
        c.text(552, y + 7, temperatures(item), 19, anchor="rt", max_width=110)
    if not rows:
        c.text(108, 178, "\u5929\u6c14\u9884\u62a5\u6682\u4e0d\u53ef\u7528", 22)
    c.draw.rounded_rectangle((32, 535, 568, 641), radius=12, fill=220)
    c.text(52, 554, "\u4eca\u65e5\u519c\u5386", 18, fill=55)
    if config["show_lunar"]:
        c.text(52, 588, lunar_line(lunar), 23, fill=25)
    c.text(548, 588, "\u6708\u76f8 " + str(lunar.getDay()), 17, fill=65, anchor="rt")
    c.text(32, 668, "\u7559\u8a00", 19)
    notes(c, (32, 694, 568, 752), config["message"], size=24, heading=False)


def paper(c, config, weather, now, lunar, power):
    """A newspaper-inspired composition with rules, columns and gray panels."""
    c.draw.rectangle((0, 0, 599, 800), fill=255)
    c.text(32, 24, config.get("gazette_title") or "\u5bb6\u5ead\u770b\u677f", 39, max_width=390)
    c.text(568, 34, power, 17, anchor="rt")
    c.rule(79, width=3)
    c.text(32, 94, date_line(now), 19)
    c.text(568, 96, config["location"], 17, anchor="rt", max_width=260)
    c.draw.rectangle((32, 132, 568, 296), fill=226)
    data = _current_weather(weather, config["show_weather"])
    c.text(52, 151, "\u4eca\u65e5\u5929\u6c14", 18, fill=55)
    if data:
        weather_icon(c, 54, 187, data.get("code"), 56, background=226, foreground=35)
        c.text(130, 182, _temperature_text(data), 56, fill=25)
        c.text(131, 248, weather_name(data.get("code")), 20, fill=70)
        high = f"{data['high']:.0f}\u00b0" if data.get("high") is not None else "--"
        low = f"{data['low']:.0f}\u00b0" if data.get("low") is not None else "--"
        c.text(544, 190, f"\u6700\u9ad8 {high}", 18, fill=65, anchor="rt")
        c.text(544, 230, f"\u6700\u4f4e {low}", 18, fill=65, anchor="rt")
    else:
        c.text(52, 204, "\u5929\u6c14\u6570\u636e\u79bb\u7ebf", 27, fill=55)
    c.rule(324, width=2)
    c.text(32, 344, "\u4e03\u65e5\u9884\u62a5", 19)
    if config["show_weather"]:
        for index, (day, item) in enumerate(forecast_days(weather, now)[:7]):
            x = 32 + index * 77
            c.text(x + 33, 380, "\u4eca\u65e5" if index == 0 else "\u5468" + "一二三四五六日"[day.weekday()], 15, anchor="mt")
            weather_icon(c, x + 10, 405, item.get("code"), 42)
            c.text(x + 33, 457, temperatures(item), 15, anchor="mt")
    c.draw.line((32, 485, 568, 485), fill=140, width=1)
    if config["show_lunar"]:
        c.text(32, 510, lunar_line(lunar), 20)
    c.text(568, 510, now.strftime("%H:%M"), 24, anchor="rt")
    c.draw.rectangle((32, 557, 568, 746), fill=57)
    c.text(52, 578, "\u7559\u8a00", 18, fill=220)
    notes(c, (49, 610, 551, 736), config["message"], size=34, inverted=True, heading=False)


GRAYSCALE_LAYOUTS = {
    "mist": mist,
    "weather_band": weather_band,
    "calendar_tiles": calendar_tiles,
    "night": night,
    "family_grid": family_grid,
    "thermo": thermo,
    "timeline": timeline,
    "paper": paper,
}
