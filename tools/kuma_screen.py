"""Render Kuma snapshots without blocking the serial loop on HTTP."""
import math
import textwrap
import threading
import time
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from uptime_kuma import fetch_snapshot

FONT = Path(__file__).resolve().parents[1] / "app/res/fonts/jetbrains-mono/JetBrainsMono-Medium.ttf"
COLORS = ("#ff657e", "#49e5ac", "#ffd16d", "#78acff", "#8295af")
LABELS = ("DOWN", "UP", "WAIT", "MAINTENANCE", "?")
WHITE = "#edf5ff"
DIM = "#92a8c1"


@lru_cache(maxsize=16)
def font(size):
    return ImageFont.truetype(str(FONT), size)


def render(rows, size, layout, tick, age, stale=False, error=False, temperature=None, notices=()):
    w, h = size
    img = Image.new("RGB", size, "#0b1322")
    d = ImageDraw.Draw(img)

    def label(x, y, value, px=16, color=WHITE, anchor="lm"):
        d.text((x, y), str(value), fill=color, font=font(px), anchor=anchor)

    def fit(value, width, px):
        limit = max(2, int(width / font(px).getlength("M")))
        return value if len(value) <= limit else value[:limit-1] + "…"

    counts = [sum(row["status"] == i for row in rows) for i in range(5)]
    down, up = counts[:2]
    accent = "#ffa54e" if stale else COLORS[0 if down else 1 if up == len(rows) else 2]
    label(16, 23, "UPTIME KUMA", 19)
    label(w-16, 23, f"{up}/{len(rows)} UP" if rows else "—", 17, accent, "rm")
    d.line((16, 44, w-16, 44), "#263850")
    label(16, h-18, "STALE" if stale else "RETRY" if error else "LIVE" if rows else "SYNC", 14, accent)
    if not rows:
        label(w//2, h//2, "Kuma unavailable" if error else "Connecting…", 19, DIM, "mm")
        return img
    label(w-16, h-18, f"{age}s ago", 14, DIM, "rm")
    n = (h-88)//29
    pages = math.ceil(len(rows)/n)
    if layout == "auto":
        issues = [r for r in rows if r["status"] != 1]
        issue_pages = math.ceil(len(issues)/n)
        cycle, slot = divmod(tick, 1 + issue_pages + math.ceil(up/n))
        if slot == 0:
            layout, tick = "overview", cycle
        elif slot <= issue_pages:
            layout, tick, rows = "issues", slot - 1, issues
        else:
            layout, tick = "list", slot - issue_pages - 1
            rows = [r for r in rows if r["status"] == 1]
            pages = math.ceil(up/n)
    if layout == "issues":
        states = [state for state in (0, 2, 4, 3) if counts[state]]
        summaries = [f"{counts[s]} {'UNKNOWN' if s == 4 else LABELS[s]}" for s in states]
        px = 12 if w < 400 else 14
        while px > 9 and sum(font(px).getlength(t) for t in summaries) + 8*(len(states)+1) > w:
            px -= 1
        widths = [font(px).getlength(t) for t in summaries]
        gap = (w - sum(widths)) / (len(states) + 1)
        x = gap
        for state, summary, width in zip(states, summaries, widths):
            label(round(x), 67, summary, px, COLORS[state])
            x += width + gap
        name_x = 130 if counts[3] else 102
        for i, row in enumerate(rows[tick*n:(tick+1)*n]):
            y = 98 + i*26
            state = row["status"]
            label(16, y, "UNKNOWN" if state == 4 else LABELS[state], 15, COLORS[state])
            label(name_x, y, fit(row["name"], w-name_x-16, 16), 16)
        label(w//2, h-18, "ALERTS" if issue_pages == 1 else f"ALERTS {tick+1}/{issue_pages}", 14, DIM, "mm")
    elif layout == "list":
        page = tick % pages
        label(w//2, h-18, f"{page+1} / {pages}", 14, DIM, "mm")
        for i, row in enumerate(rows[page*n:(page+1)*n]):
            y = 65+i*29
            state = row["status"]
            d.ellipse((16, y-5, 26, y+5), fill=COLORS[state])
            label(35, y, fit(row["name"], w-(232 if state == 3 else 195), 15), 15)
            ping = row["ping"]
            detail = f"{ping}ms" if state == 1 and ping is not None else LABELS[state]
            label(w-99, y, detail, 13, COLORS[state], "rm")
            uptime = row["uptime"]
            label(w-16, y, f"{uptime:.2%}" if uptime is not None else "—", 14, DIM, "rm")
    elif layout == "grid":
        cols = max(1, math.ceil(math.sqrt(len(rows)*(w-32)/(h-128))))
        lines = math.ceil(len(rows)/cols)
        dx, dy = (w-32)/cols, (h-128)/lines
        for i, row in enumerate(rows):
            x, y = 16+i%cols*dx, 58+i//cols*dy
            d.rounded_rectangle((x, y, x+max(1, dx-5), y+max(1, dy-5)), 4, COLORS[row["status"]])
        focus = [r for r in rows if r["status"] != 1] or rows
        item = focus[tick % len(focus)]
        label(16, h-51, fit(LABELS[item["status"]] + "  " + item["name"], w-32, 16), 16, COLORS[item["status"]])
    else:
        clock = time.localtime()
        temp = f"{temperature:.0f}°C" if temperature is not None else "—"
        d.line((w//2, 59, w//2, 140), "#263850")
        label(w//4, 88, f"{up} / {len(rows)}", min(44, w//11), accent, "mm")
        label(w//4, 128, "SERVICES ONLINE", min(15, w//23), DIM, "mm")
        label(3*w//4, 72, time.strftime("%H:%M:%S", clock), min(30, w//12), WHITE, "mm")
        label(3*w//4, 103, time.strftime("%d/%m/%Y", clock), 16, DIM, "mm")
        label(3*w//4, 131, f"CPU {temp}", 16, "#78acff", "mm")
        if notices:
            blue = COLORS[3]
            d.rounded_rectangle((12, 190, w-12, 261), 8, "#142945")
            d.rounded_rectangle((12, 196, 15, 255), 1, blue)
            slides = []
            for title, description in notices:
                lines = textwrap.wrap(description, int((w-52)/font(14).getlength("M"))) or [""]
                slides.extend((title, lines[j:j+2]) for j in range(0, len(lines), 2))
            title, lines = slides[tick % len(slides)]
            label(25, 205, fit("BẢO TRÌ  " + title, w-50, 16), 16, blue)
            for i, line in enumerate(lines):
                label(25, 228+i*19, line, 14)
        elif up == len(rows):
            label(w//2, (h+160)//2, "All systems operational", 17, accent, "mm")
        else:
            d.rounded_rectangle((20, 213, w-20, 225), 6, "#263850")
            if up:
                d.rounded_rectangle((20, 213, 20+round((w-40)*up/len(rows)), 225), 6, accent)
    return img


def run(lcd, stop, config):
    from screen_events import cpu_temperature

    interval = config["interval"]
    snapshot = ([], [], 0, False)

    def poll():
        nonlocal snapshot
        while not stop.is_set():
            try:
                rows, notices = fetch_snapshot(config["url"])
                rows.sort(key=lambda row: row["status"] != 0)
                snapshot = (rows, notices, time.monotonic(), False)
            except Exception as exc:
                if not snapshot[-1]:
                    print("Kuma:", exc, flush=True)
                snapshot = (*snapshot[:-1], True)
            stop.wait(interval)

    threading.Thread(target=poll, daemon=True).start()
    start = time.monotonic()
    next_read = start
    temperature = None
    while not stop.is_set():
        rows, notices, updated, error = snapshot
        now = time.monotonic()
        if now >= next_read:
            temperature = cpu_temperature()
            next_read = now + 5
        age = int(now-updated)
        lcd.DisplayPILImage(render(rows, (lcd.get_width(), lcd.get_height()), config["layout"],
                                   int((now-start)//config["seconds"]), age, bool(rows and age >= 2*interval),
                                   error, temperature, notices))
        stop.wait(1)
