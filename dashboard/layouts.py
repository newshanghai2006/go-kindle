from datetime import timedelta
from math import cos, pi, sin

from .weather import weather_name


def forecast_days(weather, now):
    data = weather.get("data") or {}
    by_date = {item["date"]: item for item in data.get("daily", [])}
    return [(day, by_date.get(day.isoformat(), {}))
            for day in (now.date() + timedelta(days=i) for i in range(7))]


def weather_icon(c, x, y, code, size, *, background=255, foreground=0):
    """Draw the WMO symbol inside a square, scalable for the forecast rows."""
    if code is None:
        c.text(x + size / 2, y + size / 3, "–", max(12, size // 2), fill=foreground, anchor="mt")
        return

    scale = size / 48
    stroke = max(1, round(scale * 2.4))

    def box(coords):
        l, t, r, b = coords
        return (x + l * scale, y + t * scale, x + r * scale, y + b * scale)

    if code <= 2:
        center_x, center_y = (24, 24) if code == 0 else (32, 17)
        radius = 11 if code == 0 else 8
        c.draw.ellipse(box((center_x-radius, center_y-radius, center_x+radius, center_y+radius)),
                       outline=foreground, width=stroke)
        for step in range(8):
            angle = step * pi / 4
            c.draw.line(box((center_x + (radius+4)*cos(angle), center_y + (radius+4)*sin(angle),
                             center_x + (radius+8)*cos(angle), center_y + (radius+8)*sin(angle))),
                        fill=foreground, width=stroke)
        if code == 0:
            return
    cloud = (6, 23, 42, 35) if code >= 45 else (6, 25, 42, 38)
    c.draw.rounded_rectangle(box(cloud), radius=6*scale, fill=background, outline=foreground, width=stroke)
    c.draw.ellipse(box((13, 14, 33, 34)), fill=background, outline=foreground, width=stroke)
    c.draw.rectangle(box((12, 26, 35, cloud[3]-3)), fill=background)
    if code >= 51:
        for drop in (14, 24, 34):
            c.draw.line(box((drop, 39, drop-3, 45)), fill=foreground, width=stroke)
    elif code >= 45:
        c.draw.line(box((9, 41, 39, 41)), fill=foreground, width=stroke)


def battery_icon(c, x, y, battery):
    c.draw.rounded_rectangle((x, y, x + 33, y + 15), radius=2, outline=0, width=2)
    c.draw.rectangle((x + 34, y + 5, x + 36, y + 10), fill=0)
    amount = 0 if not battery or battery.get("stale") else round(battery["percent"] * 25 / 100)
    if amount:
        c.draw.rectangle((x + 4, y + 4, x + 3 + amount, y + 11), fill=0)


def forecast_title(c, x, y, weather, visible, width):
    c.text(x, y, "七日天气", 23)
    if not visible:
        status = "已关闭"
    elif weather.get("demo"):
        status = "演示数据"
    elif not weather.get("data"):
        status = "天气离线"
    elif not weather["data"].get("daily"):
        status = "等待七日预报"
    else:
        status = "缓存预报" if weather.get("stale") else "最高 / 最低"
    c.text(x + width, y + 6, status, 13, anchor="rt")


def temperatures(day):
    high, low = (f'{day[key]:.0f}°' if day.get(key) is not None else "–" for key in ("high", "low"))
    return f"{high}/{low}"


def forecast_columns(c, x, y, width, weather, now, visible, style="icons-first"):
    forecast_title(c, x, y, weather, visible, width)
    c.rule(y + 34, x, x + width, width=1)
    if not visible:
        return
    cell = width / 7
    for i, (day, item) in enumerate(forecast_days(weather, now)):
        center = round(x + (i + .5) * cell)
        code = item.get("code")
        if i:
            edge = round(x + i * cell)
            c.draw.line((edge, y + 42, edge, y + (234 if style == "tall" else 169)), fill=0)
        if style == "tall":
            c.text(center, y + 49, "周" + "一二三四五六日"[day.weekday()], 22, anchor="mt")
            c.text(center, y + 80, f"{day.month}/{day.day}", 14, anchor="mt")
            weather_icon(c, center - 25, y + 105, code, 50)
            c.text(center, y + 171, weather_name(code) if code is not None else "–", 21, max_width=cell-6, anchor="mt")
            c.text(center, y + 207, temperatures(item), 20, max_width=cell-6, anchor="mt")
        elif style == "icons-first":
            weather_icon(c, center - 22, y + 42, code, 44)
            c.text(center, y + 93, "周" + "一二三四五六日"[day.weekday()], 19, anchor="mt")
            c.text(center, y + 120, weather_name(code) if code is not None else "–", 18, max_width=cell-6, anchor="mt")
            c.text(center, y + 147, temperatures(item), 19, max_width=cell-6, anchor="mt")
        else:
            c.text(center, y + 46, "周" + "一二三四五六日"[day.weekday()], 20, anchor="mt")
            weather_icon(c, center - 22, y + 74, code, 44)
            c.text(center, y + 123, weather_name(code) if code is not None else "–", 18, max_width=cell-6, anchor="mt")
            c.text(center, y + 149, temperatures(item), 19, max_width=cell-6, anchor="mt")


def lunar_line(lunar):
    return "农历" + lunar.getMonthInChinese() + "月" + lunar.getDayInChinese()


def lunar_year(lunar):
    return lunar.getYearInGanZhi() + "年 " + lunar.getYearShengXiao()


def notes(c, box, message, *, card=False, size=68, inverted=False, heading=True):
    x, y, right, bottom = box
    if card:
        c.draw.rounded_rectangle(box, radius=10, outline=0, width=2, fill=0 if inverted else None)
    foreground = 255 if inverted else 0
    x, right = x + 15, right - 15
    if heading:
        c.text(x, y + 14, "留言条", 28, fill=foreground)
        c.draw.line((x, y + 53, right, y + 53), fill=foreground)
    if not message.strip():
        return
    paragraphs = message.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    width = right - x
    text_top = y + (67 if heading else 4)
    available = bottom - text_top
    # Keep short handwritten lines together if a modest size reduction fits them.
    smallest = max(12, round(size * 0.7))
    for candidate in range(size, smallest - 1, -1):
        font = c.font(candidate)
        if all(c.draw.textlength(line, font=font) <= width for line in paragraphs):
            size = candidate
            break
    for font_size in range(size, 11, -1):
        font = c.font(font_size)
        lines = []
        for paragraph in paragraphs:
            line = ""
            for char in paragraph:
                if line and c.draw.textlength(line + char, font=font) > width:
                    lines.append(line)
                    line = ""
                line += char
            lines.append(line)
        step = round(font_size * 1.27)
        if len(lines) * step <= available:
            break
    max_lines = max(1, available // step)
    visible = lines[:max_lines]
    if len(lines) > max_lines:
        visible[-1] += "…"
    top = text_top + max(0, (available - len(visible) * step) // 3)
    for i, line in enumerate(visible):
        c.text(x, top + i * step, line, font_size, fill=foreground, max_width=width)


SEGMENTS = ("abcdef", "bc", "abdeg", "abcdg", "bcfg", "acdfg", "acdefg", "abc", "abcdefg", "abcdfg")


def digital_pair(c, value, y):
    # Seven segment digits shaped from polygons to avoid a separate clock font.
    for index, digit in enumerate(value):
        x = 48 + index * 70
        for name in SEGMENTS[int(digit)]:
            if name in "agd":
                line_y = {"a": 0, "g": 49, "d": 98}[name]
                shape = [(9, line_y), (49, line_y), (55, line_y + 6),
                         (49, line_y + 12), (9, line_y + 12), (3, line_y + 6)]
            else:
                line_x = 0 if name in "fe" else 47
                line_y = 8 if name in "fb" else 57
                shape = [(line_x + 6, line_y), (line_x + 12, line_y + 6), (line_x + 12, line_y + 38),
                         (line_x + 6, line_y + 44), (line_x, line_y + 38), (line_x, line_y + 6)]
            c.draw.polygon([(x + dx, y + dy) for dx, dy in shape], fill=0)


def draw_note_layout(c, config, weather, now, lunar, battery, power):
    template = config["template"]
    visible = config["show_weather"]
    lunar_visible = config["show_lunar"]
    message = config["message"].strip()
    extra = config["message_secondary"].strip()
    date = f"{now.month}月{now.day}日"
    weekday = "星期" + "一二三四五六日"[now.weekday()]
    clock = now.strftime("%H:%M")

    if template == "centered":
        c.text(32, 31, f"{date}  {weekday}", 25, max_width=380)
        c.text(568, 34, power, 20, anchor="rt")
        c.text(300, 78, clock, 143, max_width=528, anchor="mt")
        c.rule(200)
        forecast_columns(c, 32, 218, 536, weather, now, visible)
        c.rule(399)
        if lunar_visible:
            c.text(32, 415, lunar_line(lunar), 27)
            c.text(32, 453, lunar_year(lunar), 23)
        c.rule(493)
        notes(c, (19, 506, 581, 752), message)
    elif template == "split":
        c.draw.rounded_rectangle((28, 28, 193, 533), radius=12, outline=0, width=2)
        c.draw.rounded_rectangle((207, 28, 572, 533), radius=12, outline=0, width=2)
        c.text(110, 50, date, 30, max_width=138, anchor="mt")
        c.text(110, 92, weekday, 25, anchor="mt")
        c.rule(130, 43, 178, width=1)
        digital_pair(c, clock[:2], 153)
        c.draw.ellipse((105, 281, 115, 291), fill=0)
        digital_pair(c, clock[3:], 309)
        battery_icon(c, 93, 454, battery)
        c.text(110, 480, power, 21, max_width=135, anchor="mt")
        forecast_title(c, 224, 48, weather, visible, 330)
        c.rule(80, 224, 554, width=1)
        if visible:
            for i, (day, item) in enumerate(forecast_days(weather, now)):
                y = 84 + i * 52
                code = item.get("code")
                c.text(225, y + 12, "周" + "一二三四五六日"[day.weekday()], 23)
                weather_icon(c, 288, y + 5, code, 38)
                c.text(338, y + 12, weather_name(code) if code is not None else "–", 22, max_width=92)
                c.text(552, y + 12, temperatures(item), 24, max_width=112, anchor="rt")
                c.rule(y + 49, 224, 554, width=1)
        if lunar_visible:
            c.text(224, 459, lunar_line(lunar), 22)
            c.text(224, 491, lunar_year(lunar), 19)
        notes(c, (28, 549, 572, 752), message, card=True, size=58)
    elif template == "cards":
        c.text(32, 42, date, 41, max_width=202)
        c.text(32, 98, weekday, 28)
        if lunar_visible:
            c.text(32, 138, lunar_line(lunar) + " · " + lunar_year(lunar), 16, max_width=202)
        c.draw.line((244, 38, 244, 161), fill=0)
        c.text(358, 61, clock, 88, max_width=213, anchor="mt")
        c.draw.line((472, 38, 472, 161), fill=0)
        c.text(522, 63, power, 18, max_width=83, anchor="mt")
        battery_icon(c, 505, 104, battery)
        c.rule(181)
        c.draw.rounded_rectangle((28, 201, 572, 504), radius=12, outline=0, width=2)
        forecast_columns(c, 43, 224, 514, weather, now, visible, style="tall")
        notes(c, (28, 526, 293, 752), message, card=True, size=45)
        notes(c, (307, 526, 572, 752), extra, card=True, size=45)
    else:
        c.text(32, 33, date, 53, max_width=270)
        c.text(32, 103, weekday, 32)
        battery_icon(c, 432, 42, battery)
        c.text(568, 41, power, 21, max_width=94, anchor="rt")
        c.text(568, 93, clock, 127, max_width=374, anchor="rt")
        c.rule(216)
        forecast_columns(c, 32, 231, 536, weather, now, visible, style="weekdays-first")
        c.rule(413)
        if lunar_visible:
            c.text(32, 429, lunar_line(lunar), 26)
            c.text(32, 464, lunar_year(lunar), 21)
        c.rule(497)
        notes(c, (28, 512, 572, 752), message, card=True)
