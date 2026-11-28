"""Steam integration: finds installed Steam games (real data from Steam's own files) and launches
them through the steam:// protocol. Nothing is downloaded; Steam must be installed and logged in."""
import os
import re
import sys
from pathlib import Path

WIN = sys.platform == "win32"
SKIP = ("Redistributable", "Steamworks", "Proton", "Steam Linux Runtime", "SteamVR")


def root(override=""):
    if override and Path(override).is_dir():
        return Path(override)
    if WIN:
        try:
            import winreg
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
            p = Path(winreg.QueryValueEx(k, "SteamPath")[0])
            if p.is_dir():
                return p
        except OSError:
            pass
        for v in ("PROGRAMFILES(X86)", "PROGRAMFILES"):
            p = Path(os.environ.get(v, "")) / "Steam"
            if p.is_dir():
                return p
    return None


def libraries(r):
    libs = [r]
    vdf = r / "steamapps" / "libraryfolders.vdf"
    if vdf.is_file():
        for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(errors="ignore")):
            p = Path(m.group(1).replace("\\\\", "\\"))
            if p.is_dir() and p not in libs:
                libs.append(p)
    return libs


def cover(r, appid):
    c = r / "appcache" / "librarycache"
    for name in (f"{appid}_library_600x900.jpg", f"{appid}_header.jpg"):
        if (c / name).is_file():
            return str(c / name)
    d = c / str(appid)
    if d.is_dir():
        for pat in ("library_600x900.jpg", "header.jpg"):
            hit = next(d.rglob(pat), None)
            if hit:
                return str(hit)
    return ""


def installed(override=""):
    r = root(override)
    if not r:
        return None, []
    out, seen = [], set()
    for lib in libraries(r):
        for f in (lib / "steamapps").glob("appmanifest_*.acf"):
            t = f.read_text(errors="ignore")
            a, n = re.search(r'"appid"\s+"(\d+)"', t), re.search(r'"name"\s+"([^"]*)"', t)
            if a and n and a.group(1) not in seen and not any(s in n.group(1) for s in SKIP):
                seen.add(a.group(1))
                out.append({"appid": a.group(1), "name": n.group(1), "cover": cover(r, a.group(1))})
    return str(r), sorted(out, key=lambda x: x["name"].lower())


def appid_from_url_file(path):
    """Steam desktop shortcuts are .url files containing steam://rungameid/<id>."""
    try:
        m = re.search(r"steam://rungameid/(\d+)", Path(path).read_text(errors="ignore"))
        return m.group(1) if m else None
    except OSError:
        return None


def launch(appid):
    if not re.fullmatch(r"\d{1,12}", str(appid)):
        return {"ok": False, "error": "Invalid Steam App ID."}
    if not WIN:
        return {"ok": False, "error": "Steam launching needs Windows."}
    try:
        os.startfile(f"steam://rungameid/{appid}")
        return {"ok": True, "mode": "process", "tracked": False}
    except OSError as e:
        return {"ok": False, "error": "Could not start Steam: " + str(e)}
