"""Launches real Windows programs. Unsupported file types are rejected, never faked."""
import os
import subprocess
import sys
import threading
import time

from PySide6.QtCore import QObject, Signal

OK_EXT = {".exe", ".lnk", ".bat", ".cmd", ".url"}


def split_args(s):
    import shlex
    try:
        return [t.strip('"') for t in shlex.split(s or "", posix=False)]
    except ValueError:
        return (s or "").split()


class Launcher(QObject):
    exited = Signal(int, int, bool)  # game id, exit code, ran longer than 4 s

    def launch(self, g):
        path = g.get("exe_path") or ""
        if not os.path.isfile(path):
            return {"ok": False, "error": "File not found: " + path}
        ext = os.path.splitext(path)[1].lower()
        if ext not in OK_EXT:
            return {"ok": False, "error": "Unsupported file type (" + (ext or "none") + "). Use .exe, .lnk, .bat, .cmd or .url."}
        cwd = g.get("workdir") or os.path.dirname(path)
        if not os.path.isdir(cwd):
            cwd = os.path.dirname(path)
        try:
            if ext in (".exe", ".bat", ".cmd"):
                cmd = [path] if ext == ".exe" else ["cmd", "/c", path]
                p = subprocess.Popen(cmd + split_args(g.get("args")), cwd=cwd)
                threading.Thread(target=self._wait, args=(g["id"], p), daemon=True).start()
                return {"ok": True, "tracked": True}
            if sys.platform == "win32":
                os.startfile(path)  # shortcuts carry their own arguments; they cannot be tracked
                return {"ok": True, "tracked": False}
            return {"ok": False, "error": "Shortcuts need Windows."}
        except OSError as e:
            msg = str(e)
            if "740" in msg:
                msg = "This game needs administrator rights. Start PS5 Console as administrator."
            return {"ok": False, "error": msg}

    def _wait(self, gid, p):
        t0 = time.time()
        code = p.wait()
        self.exited.emit(gid, code, (time.time() - t0) > 4)
