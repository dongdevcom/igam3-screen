"""Public Uptime Kuma status page client."""
import json
import re
from urllib.parse import urlsplit

import requests


def api(url):
    parts = urlsplit(url.strip())
    match = re.fullmatch(r"(.*)/status/([a-zA-Z0-9_-]+)/?", parts.path)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username is not None or not match:
        raise ValueError("Expected https://host/status/slug")
    prefix, slug = match.groups()
    return f"{parts.scheme}://{parts.netloc}{prefix}/api/status-page/", slug


def parse(page, beats):
    rows = []
    for group in page["publicGroupList"]:
        for monitor in group["monitorList"]:
            key = str(monitor["id"])
            history = beats["heartbeatList"].get(key) or [{}]
            latest = history[-1]
            status = latest.get("status")
            rows.append(dict(name=monitor["name"], group=group["name"],
                             status=status if status in (0, 1, 2, 3) else 4,
                             ping=latest.get("ping"), uptime=beats.get("uptimeList", {}).get(key + "_24")))
    if not rows:
        raise ValueError("No public monitors")
    return rows


def maintenance(page):
    notices = []
    for item in page.get("maintenanceList") or []:
        if not item.get("active", True) or item.get("status") in ("ended", "inactive", "paused"):
            continue
        title = " ".join((item.get("title") or "").split())
        description = " ".join((item.get("description") or "").split())
        if title or description:
            notices.append((title, description))
    return notices


def fetch_snapshot(url):
    base, slug = api(url)

    def read(path):
        with requests.get(base + path, timeout=(5, 10), allow_redirects=False, stream=True) as response:
            response.raise_for_status()
            if response.is_redirect:
                raise ValueError("Use the final status page URL")
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > 8_000_000:
                    raise ValueError("Kuma response too large")
            return json.loads(body)

    page = read(slug)
    return parse(page, read("heartbeat/" + slug)), maintenance(page)


def fetch(url):
    return fetch_snapshot(url)[0]
