"""Python <-> JavaScript bridge (QWebChannel). Every slot returns JSON text."""
import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Signal, Slot
from PySide6.QtWidgets import QApplication, QFileDialog

from . import db, devices, emu, icons, paths, steam, sysinfo, voice
from .launcher import Launcher
from .music import Music

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0
IMG = "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
J = lambda o: json.dumps(o, ensure_ascii=False)


def furl(p):
    return QUrl.fromLocalFile(p).toString() if p and os.path.isfile(p) else ""


class Bridge(QObject):
    gameExited = Signal(int, int, bool)
    bluetooth = Signal(str)
    heard = Signal(str)
    embedClosed = Signal()
    iconsReady = Signal(str)

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.music = Music(self)
        self.launcher = Launcher(self)
        self.launcher.exited.connect(self._on_exit)
        self._t0 = {}

    # ---------- settings ----------
    @Slot(result=str)
    def getSettings(self):
        return J(db.all_settings())

    @Slot(str, str)
    def setSetting(self, k, v):
        db.set_setting(k, v)

    @Slot(str)
    def saveSettings(self, js):
        db.set_many(json.loads(js))

    # ---------- file pickers ----------
    @Slot(str, result=str)
    def browse(self, kind):
        w = self.win
        if kind == "dir":
            return J(QFileDialog.getExistingDirectory(w, "Choose folder"))
        if kind == "audio":
            return J(QFileDialog.getOpenFileNames(w, "Choose audio files", "", "Audio (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.wma *.opus)")[0])
        if kind == "image":
            return J(QFileDialog.getOpenFileName(w, "Choose picture", "", IMG)[0])
        return J(QFileDialog.getOpenFileName(w, "Choose a game, app or ROM file", "", "All files (*.*)")[0])

    @Slot(result=str)
    def pickArt(self):
        src = QFileDialog.getOpenFileName(self.win, "Choose artwork", "", IMG)[0]
        if not src:
            return J(None)
        dst = str(paths.ART / f"{int(time.time() * 1000)}{os.path.splitext(src)[1].lower()}")
        shutil.copy2(src, dst)
        return J({"path": dst, "url": furl(dst)})

    # ---------- library ----------
    @Slot(result=str)
    def listGames(self):
        rows = db.list_games()
        for g in rows:
            g["cover_url"], g["art_url"], g["logo_url"] = furl(g["cover"]), furl(g["hero"]), furl(g["logo"])
        return J(rows)

    @Slot(str, result=str)
    def saveGame(self, js):
        d = json.loads(js)
        if not d.get("name") or not d.get("exe_path"):
            return J({"ok": False, "error": "Name and file/address are required."})
        c = emu.classify(d["exe_path"])
        d["type"] = c["type"]
        if c["type"] == "steam":
            d["exe_path"], d["type"] = c["appid"], "steam"
        return J({"ok": True, "id": db.save_game(d), "class": c})

    @Slot(int)
    def deleteGame(self, i):
        db.remove_game(i)

    @Slot()
    def clearGames(self):
        db.clear_games()

    @Slot(str, result=str)
    def classify(self, path):
        return J(emu.classify(path))

    @Slot(str, str, result=str)
    def setEmulator(self, ext, path):
        if ext and os.path.isfile(path):
            db.set_setting("emu:" + ext.lower(), path)
            return J({"ok": True})
        return J({"ok": False, "error": "Choose the emulator's .exe file."})

    @Slot(result=str)
    def emulators(self):
        return J({k[4:]: v for k, v in db.all_settings().items() if k.startswith("emu:")})

    @Slot(int, result=str)
    def launchGame(self, gid):
        g = db.get_game(gid)
        if not g:
            return J({"ok": False, "error": "Not found."})
        t, path = g["type"], g["exe_path"]
        if t == "steam":
            return J(steam.launch(path))
        if t == "url":
            return J(self._embed(path, g["name"]))
        c = emu.classify(path)
        if c["type"] == "html":
            db.played(gid)
            return J(self._embed(QUrl.fromLocalFile(path).toString(), g["name"], kiosk=True))
        if c["type"] == "rom":
            db.played(gid)
            return J(self._embed(emu.serve_rom(path, c["core"], g["name"]), g["name"], kiosk=True))
        if c["type"] == "emu":
            args = [c["emulator"], path]
            try:
                p = subprocess.Popen(args, cwd=os.path.dirname(c["emulator"]))
                db.played(gid)
                return J({"ok": True, "mode": "process", "tracked": False})
            except OSError as e:
                return J({"ok": False, "error": str(e)})
        if c["type"] in ("exe", "steam"):
            r = self.launcher.launch(g)
            if r.get("ok"):
                db.played(gid)
                self._t0[gid] = time.time()
                r["mode"] = "process"
                if r.get("tracked"):
                    self.win.showMinimized()
            return J(r)
        return J({"ok": False, "error": c["label"]})

    def _on_exit(self, gid, code, long_run):
        t0 = self._t0.pop(gid, None)
        if t0:
            db.played(gid, time.time() - t0)
        self.win.restore_screen()
        self.win.raise_()
        self.win.activateWindow()
        self.gameExited.emit(gid, code, long_run)

    def _embed(self, url, title, kiosk=False):
        self.win.show_browser(url, kiosk)
        return {"ok": True, "mode": "embed"}

    # ---------- steam ----------
    @Slot(result=str)
    def steamGames(self):
        r, games = steam.installed(db.get_setting("steam_path"))
        for g in games:
            g["cover_url"] = furl(g["cover"])
        return J({"root": r, "games": games})

    @Slot(str, result=str)
    def launchSteam(self, appid):
        return J(steam.launch(appid))

    @Slot(str)
    def steamStore(self, appid):
        if re.fullmatch(r"\d{1,12}", appid) and WIN:
            os.startfile(f"steam://store/{appid}")

    # ---------- browser ----------
    @Slot(str, result=str)
    def openBrowser(self, url):
        if not url.lower().startswith(("http://", "https://")):
            return J({"ok": False, "error": "Only http/https addresses."})
        self.win.show_browser(url, False)
        return J({"ok": True})

    @Slot(str)
    def openExternal(self, url):
        if url.lower().startswith(("http://", "https://")):
            webbrowser.open(url)

    @Slot(result=str)
    def bookmarks(self):
        return J(db.bookmarks())

    @Slot(result=str)
    def history(self):
        return J(db.history(40))

    @Slot()
    def clearHistory(self):
        db.clear_history()

    # ---------- camera photos ----------
    @Slot(str, result=str)
    def savePhoto(self, data_url):
        try:
            raw = base64.b64decode(data_url.split(",", 1)[1])
            p = paths.PHOTOS / time.strftime("PlayBox_%Y%m%d_%H%M%S.jpg")
            p.write_bytes(raw)
            return J({"ok": True, "name": p.name, "url": furl(str(p))})
        except Exception as e:
            return J({"ok": False, "error": str(e)})

    @Slot(result=str)
    def listPhotos(self):
        fs = sorted(paths.PHOTOS.glob("*.jpg"), key=lambda f: f.stat().st_mtime, reverse=True)[:60]
        return J([{"name": f.name, "url": furl(str(f))} for f in fs])

    @Slot(str)
    def deletePhoto(self, name):
        f = paths.PHOTOS / os.path.basename(name)
        if f.is_file():
            f.unlink()

    # ---------- notes ----------
    @Slot(result=str)
    def listNotes(self):
        return J(db.notes())

    @Slot(str, result=str)
    def saveNote(self, js):
        return J({"id": db.save_note(json.loads(js))})

    @Slot(int)
    def deleteNote(self, i):
        db.delete_note(i)

    @Slot(str, str, result=str)
    def exportNote(self, title, body):
        f = QFileDialog.getSaveFileName(self.win, "Export note", re.sub(r"[^\w\- ]", "", title or "note") + ".txt", "Text (*.txt)")[0]
        if f:
            Path(f).write_text(body, encoding="utf-8")
        return J({"ok": bool(f)})

    # ---------- backup ----------
    @Slot(result=str)
    def exportData(self):
        f = QFileDialog.getSaveFileName(self.win, "Save PlayBox backup", "playbox-backup.json", "JSON (*.json)")[0]
        if f:
            Path(f).write_text(json.dumps(db.export_all(), ensure_ascii=False, indent=1), encoding="utf-8")
        return J({"ok": bool(f)})

    @Slot(result=str)
    def importData(self):
        f = QFileDialog.getOpenFileName(self.win, "Open PlayBox backup", "", "JSON (*.json)")[0]
        if not f:
            return J({"ok": False})
        try:
            db.import_all(json.loads(Path(f).read_text(encoding="utf-8")))
            return J({"ok": True})
        except (OSError, ValueError) as e:
            return J({"ok": False, "error": str(e)})

    # ---------- music ----------
    @Slot(str, str, result=str)
    def musicOp(self, op, arg):
        m = self.music
        if op == "files":
            m.add_files(json.loads(self.browse("audio")))
        elif op == "folder":
            d = json.loads(self.browse("dir"))
            if d:
                m.add_folder(d)
        elif op == "toggle":
            m.toggle()
        elif op == "next":
            m.next()
        elif op == "prev":
            m.prev()
        elif op == "play":
            m.play_index(int(arg))
        elif op == "remove":
            m.remove(int(arg))
        elif op == "clear":
            m.clear()
        elif op == "seek":
            m.seek(float(arg))
        elif op == "volume":
            m.set_volume(float(arg))
        elif op == "mute":
            m.mute()
        elif op == "shuffle":
            m.shuffle = not m.shuffle
        elif op == "repeat":
            m.cycle_repeat()
        elif op == "pause":
            m.p.pause()
        return J(m.state())

    # ---------- hardware / devices ----------
    @Slot(result=str)
    def stats(self):
        return J(sysinfo.snapshot())

    @Slot(bool)
    def monitor(self, on):
        sysinfo.MON.start() if on else sysinfo.MON.stop()

    @Slot(result=str)
    def controllers(self):
        return J(devices.xinput_controllers())

    @Slot()
    def refreshBluetooth(self):
        threading.Thread(target=lambda: self.bluetooth.emit(J({"devices": devices.bluetooth_devices(), "output": devices.default_output()})),
                         daemon=True).start()

    @Slot(int)
    def volume(self, d):
        devices.volume_key(d)

    @Slot(str)
    def listen(self, lang):
        threading.Thread(target=lambda: self.heard.emit(voice.listen(lang)), daemon=True).start()

    @Slot(str)
    def speak(self, t):
        voice.speak(t)

    @Slot()
    def micSettings(self):
        if WIN:
            os.startfile("ms-settings:privacy-microphone")

    # ---------- power / window ----------
    @Slot(str, bool, result=str)
    def power(self, op, confirmed):
        if not WIN:
            return J({"ok": False, "error": "Power controls need Windows."})
        if op == "cancel":
            subprocess.run(["shutdown", "/a"], creationflags=NOWIN)
            return J({"ok": True})
        if not confirmed:
            return J({"ok": False, "error": "Confirmation required."})
        cmd = {"shutdown": ["shutdown", "/s", "/t", "5"], "restart": ["shutdown", "/r", "/t", "5"],
               "sleep": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]}.get(op)
        if not cmd:
            return J({"ok": False, "error": "Unknown action."})
        subprocess.Popen(cmd, creationflags=NOWIN)
        return J({"ok": True})

    @Slot()
    def fullscreen(self):
        self.win.showNormal() if self.win.isFullScreen() else self.win.showFullScreen()

    @Slot()
    def quit(self):
        QApplication.quit()

    @Slot()
    def steamOpen(self):
        if WIN:
            os.startfile("steam://open/main")

    @Slot(str, result=str)
    def fetchIcons(self, js):
        """Returns icons that are already cached; downloads the rest in the background and emits iconsReady."""
        domains = [d for d in json.loads(js) if isinstance(d, str)][:60]
        have = {d: furl(icons.cached(d)) for d in domains if icons.cached(d)}
        todo = [d for d in domains if d not in have]

        def work():
            got = {}
            for d in todo:
                p = icons.fetch(d)
                if p:
                    got[d] = furl(p)
            if got:
                self.iconsReady.emit(J(got))
        if todo:
            threading.Thread(target=work, daemon=True).start()
        return J(have)
