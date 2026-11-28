"""Real site icons (favicons) for apps, browser shortcuts and web games. Downloaded once, cached in %APPDATA%\\PlayBox\\icons."""
import re
import urllib.request

from . import paths

ICONS = paths.DATA / "icons"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PlayBox"}
OK = re.compile(r"^[a-z0-9.-]{3,80}$")


def _p(domain):
    return ICONS / (domain + ".png")


def cached(domain):
    p = _p(domain)
    return str(p) if p.is_file() and p.stat().st_size > 300 else ""


def fetch(domain):
    if not OK.match(domain):
        return ""
    if cached(domain):
        return cached(domain)
    ICONS.mkdir(parents=True, exist_ok=True)
    for url in (f"https://www.google.com/s2/favicons?domain={domain}&sz=256", f"https://icons.duckduckgo.com/ip3/{domain}.ico"):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=8).read()
            if len(data) > 300:
                _p(domain).write_bytes(data)
                return str(_p(domain))
        except Exception:
            continue
    return ""
