"""Decides what a file really is, and whether PlayBox can play it. Never pretends."""
import http.server
import json
import os
import threading
import uuid
from pathlib import Path

from . import db, steam

NATIVE = {".exe", ".lnk", ".bat", ".cmd"}
WEB = {".html", ".htm"}
EJS = {".nes": "nes", ".sfc": "snes", ".smc": "snes", ".gb": "gb", ".gbc": "gb", ".gba": "gba", ".nds": "nds",
       ".n64": "n64", ".z64": "n64", ".v64": "n64", ".md": "segaMD", ".gen": "segaMD", ".smd": "segaMD",
       ".sms": "segaMS", ".gg": "segaGG", ".a26": "atari2600", ".pce": "pce", ".cue": "psx", ".pbp": "psx", ".chd": "psx"}
NEEDS_EMU = {".iso": "PSP / PS2 / GameCube disc (PPSSPP, PCSX2, Dolphin)", ".cso": "PSP disc (PPSSPP)", ".wbfs": "Wii (Dolphin)",
             ".rvz": "GameCube/Wii (Dolphin)", ".3ds": "Nintendo 3DS (Citra)", ".xci": "Switch", ".nsp": "Switch"}


def classify(path):
    """-> {type, label, ext, core?}. type: exe | html | rom | steam | emu | need_emu | url | unknown"""
    if str(path).lower().startswith(("http://", "https://")):
        return {"type": "url", "label": "Web game / website (plays inside PlayBox, needs internet)", "ext": ""}
    p = Path(path)
    ext = p.suffix.lower()
    if not p.is_file():
        return {"type": "unknown", "label": "File not found.", "ext": ext}
    if ext == ".url":
        a = steam.appid_from_url_file(path)
        return ({"type": "steam", "label": f"Steam game (App ID {a}) - launched through Steam", "ext": ext, "appid": a} if a
                else {"type": "exe", "label": "Internet shortcut - opened with Windows", "ext": ext})
    if ext in NATIVE:
        return {"type": "exe", "label": "Windows program - launched directly", "ext": ext}
    if ext in WEB:
        return {"type": "html", "label": "HTML game - plays inside PlayBox", "ext": ext}
    prof = db.get_setting("emu:" + ext)
    if prof and os.path.isfile(prof):
        return {"type": "emu", "label": f"Plays with your emulator: {Path(prof).name}", "ext": ext, "emulator": prof}
    if ext in EJS:
        return {"type": "rom", "label": f"Console game ({EJS[ext]}) - built-in emulator (EmulatorJS, needs internet the first time)",
                "ext": ext, "core": EJS[ext]}
    if ext in NEEDS_EMU:
        return {"type": "need_emu", "label": "Needs an emulator program for this file: " + NEEDS_EMU[ext], "ext": ext}
    if ext == ".apk":
        return {"type": "unknown", "label": "Android apps (.apk) are not Windows programs, so this cannot be played.", "ext": ext}
    return {"type": "unknown", "label": f"Not playable: PlayBox does not know how to run '{ext or 'this'}' files.", "ext": ext}


# ---- tiny local web server so EmulatorJS can read the ROM (127.0.0.1 only) ----
_reg, _srv = {}, None
CDN = "https://cdn.emulatorjs.org/stable/data/"


class _H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        p = self.path.split("?")[0]
        try:
            if p.startswith("/rom/"):
                e = _reg.get(p[5:].split(".")[0])
                if not e or not os.path.isfile(e["path"]):
                    return self.send_error(404)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(os.path.getsize(e["path"])))
                self.end_headers()
                with open(e["path"], "rb") as f:
                    while True:
                        b = f.read(1 << 20)
                        if not b:
                            break
                        self.wfile.write(b)
            elif p.startswith("/emu/"):
                e = _reg.get(p[5:])
                if not e:
                    return self.send_error(404)
                html = ("<!doctype html><meta charset=utf-8><body style='margin:0;background:#000;height:100vh'><div id=game style='width:100%;height:100%'></div><script>"
                        f"EJS_player='#game';EJS_core={json.dumps(e['core'])};EJS_gameUrl='/rom/{p[5:]}'+{json.dumps(e['ext'])};"
                        f"EJS_gameName={json.dumps(e['name'])};EJS_pathtodata={json.dumps(CDN)};EJS_startOnLoaded=true;</script>"
                        f"<script src='{CDN}loader.js'></script>").encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
            else:
                self.send_error(404)
        except (ConnectionError, OSError):
            pass


def serve_rom(path, core, name):
    global _srv
    if _srv is None:
        _srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
        threading.Thread(target=_srv.serve_forever, daemon=True).start()
    tok = uuid.uuid4().hex[:12]
    _reg[tok] = {"path": path, "core": core, "name": name, "ext": Path(path).suffix.lower()}
    return f"http://127.0.0.1:{_srv.server_address[1]}/emu/{tok}"
