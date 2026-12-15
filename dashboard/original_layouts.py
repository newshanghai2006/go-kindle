from datetime import date
from math import cos, pi, sin

from .config import DEFAULT_GAZETTE_TITLE
from .layouts import battery_icon, forecast_days, forecast_title, lunar_line, notes, temperatures, weather_icon
from .weather import weather_name


WEEK = "一二三四五六日"


def date_line(now):
    return f"{now.month}月{now.day}日 · 星期{WEEK[now.weekday()]}"


def forecast_strip(c, weather, now, y, *, count):
    step = 536 / count
    for index, (day, item) in enumerate(forecast_days(weather, now)[:count]):
        x = round(32 + step * index)
        center = round(32 + step * (index + 0.5))
        if index:
            c.draw.line((x, y + 5, x, y + 124), fill=0)
        label = "今天" if index == 0 else "周" + WEEK[day.weekday()]
        c.text(center, y + 7, label, 22 if count == 3 else 19, anchor="mt")
        weather_icon(c, center - 23, y + 39, item.get("code"), 46)
        c.text(center, y + 94, temperatures(item), 25, max_width=step - 12, anchor="mt")


def forecast_chart(c, weather, now):
    samples = forecast_days(weather, now)
    values = [item[key] for _, item in samples for key in ("high", "low") if item.get(key) is not None]
    if not values:
        c.text(300, 349, "等待七日预报", 25, anchor="mt")
        return
    low, high = min(values), max(values)
    span = max(1, high - low)
    for y in (306, 348, 390):
        for x in range(53, 551, 9):
            c.draw.line((x, y, x + 3, y), fill=0)
    for key, filled in (("high", True), ("low", False)):
        previous = None
        for index, (_, item) in enumerate(samples):
            value = item.get(key)
            if value is None:
                previous = None
                continue
            x = 63 + 79 * index
            y = round(390 - 84 * (value - low) / span)
            if previous is not None:
                c.draw.line((*previous, x, y), fill=0, width=2)
            c.draw.ellipse((x - 4, y - 4, x + 4, y + 4), fill=0 if filled else 255, outline=0, width=2)
            c.text(x, y - 25 if filled else y + 9, f"{value:.0f}°", 15, anchor="mt")
            previous = (x, y)
    for index, (day, _) in enumerate(samples):
        c.text(63 + 79 * index, 428, "周" + WEEK[day.weekday()], 17, anchor="mt")


def gazette(c, config, weather, now, lunar, battery, power):
    c.text(32, 28, config.get("gazette_title", DEFAULT_GAZETTE_TITLE), 58, max_width=350)
    c.text(568, 33, config["location"], 17, max_width=175, anchor="rt")
    c.text(568, 65, power, 18, anchor="rt")
    c.rule(105, width=4)
    c.rule(113, width=1)
    c.text(32, 133, date_line(now), 23, max_width=259)
    if config["show_lunar"]:
        c.text(32, 173, lunar_line(lunar), 19, max_width=240)
    c.text(568, 130, now.strftime("%H:%M"), 99, max_width=265, anchor="rt")
    c.rule(220)
    visible = config["show_weather"]
    forecast_title(c, 32, 239, weather, visible, 536)
    if visible:
        forecast_chart(c, weather, now)
    c.rule(462, width=1)

    has_details = config["show_almanac"] or config["show_year_progress"]
    if config["show_almanac"]:
        c.text(32, 481, "节气", 19)
        term = lunar.getNextJieQi(True)
        days = (date.fromisoformat(term.getSolar().toYmd()) - now.date()).days
        c.text(32, 511, f"{term.getName()} · {days}天后", 27, max_width=246)
    if config["show_year_progress"]:
        start, end = date(now.year, 1, 1), date(now.year + 1, 1, 1)
        fraction = (now.date() - start).days / (end - start).days
        if config["show_almanac"]:
            c.draw.line((300, 481, 300, 539), fill=0)
        c.text(325, 481, "年度进度", 19)
        c.text(325, 511, f"{fraction:.0%}", 27)
        c.draw.rectangle((409, 519, 568, 532), outline=0)
        filled = round(154 * fraction)
        if filled:
            c.draw.rectangle((412, 522, 411 + filled, 529), fill=0)
    notes(c, (17, 552 if has_details else 478, 583, 754), config["message"], size=46)


def dial(c, config, weather, now, lunar, battery, power):
    c.text(32, 30, date_line(now), 24, max_width=390)
    c.text(568, 33, power, 19, anchor="rt")
    if config["show_lunar"]:
        c.text(32, 67, lunar_line(lunar), 18)

    cx, cy, radius = 300, 291, 173
    c.draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=0, width=3)

    def point(angle, distance):
        return cx + sin(angle) * distance, cy - cos(angle) * distance

    for minute in range(60):
        major = minute % 5 == 0
        angle = minute * pi / 30
        c.draw.line((*point(angle, radius - 9), *point(angle, radius - (23 if major else 15))),
                    fill=0, width=3 if major else 1)
    for hour in (12, 3, 6, 9):
        x, y = point(hour * pi / 6, radius - 51)
        c.text(x, y - 13, str(hour), 26, anchor="mt")
    hour_angle = (now.hour + now.minute / 60) * pi / 6
    minute_angle = now.minute * pi / 30
    c.draw.line((cx, cy, *point(hour_angle, 94)), fill=0, width=10)
    c.draw.line((cx, cy, *point(minute_angle, 128)), fill=0, width=5)
    c.draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=0)

    c.text(300, 483, now.strftime("%H:%M"), 42, anchor="mt")
    c.rule(542)
    if config["show_weather"]:
        forecast_strip(c, weather, now, 550, count=3)
        c.rule(685, width=1)
        notes(c, (17, 693, 583, 755), config["message"], size=31, heading=False)
    else:
        notes(c, (17, 554, 583, 755), config["message"], size=48)


def ink(c, config, weather, now, lunar, battery, power):
    c.text(32, 28, date_line(now), 25, max_width=367)
    battery_icon(c, 421, 32, battery)
    c.text(568, 32, power, 19, anchor="rt")
    c.rule(67, width=1)
    c.text(32, 87, now.strftime("%H:%M"), 110, max_width=353)
    data = weather.get("data") if config["show_weather"] else None
    if data:
        weather_icon(c, 442, 78, data["code"], 47)
        c.text(568, 102, f'{data["temperature"]:.0f}°', 39, max_width=74, anchor="rt")
        c.text(568, 155, weather_name(data["code"]), 20, anchor="rt")
    if config["show_lunar"]:
        c.text(32, 195, lunar_line(lunar), 20)
    note_bottom = 563 if config["show_weather"] else 749
    notes(c, (28, 238, 572, note_bottom), config["message"], card=True, size=66, inverted=True)
    if config["show_weather"]:
        forecast_title(c, 32, 589, weather, True, 536)
        c.rule(622, width=1)
        forecast_strip(c, weather, now, 628, count=7)


ORIGINAL_LAYOUTS = {"gazette": gazette, "dial": dial, "ink": ink}
