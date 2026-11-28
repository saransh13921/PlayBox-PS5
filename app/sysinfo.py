"""Real hardware information. Anything the OS does not expose is returned as None
and shown as "Not available" in the UI. Nothing is faked."""
import csv
import io
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time

import psutil

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0  # CREATE_NO_WINDOW
_static = {}


def ps(cmd, timeout=10, stdin=None):
    """Run a fixed PowerShell snippet (never built from user/voice input)."""
    if not WIN:
        return ""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            capture_output=True, text=True, timeout=timeout, creationflags=NOWIN, input=stdin)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def cpu_name():
    if "cpu" not in _static:
        name = None
        if WIN:
            try:
                import winreg
                k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                name = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
            except Exception:
                name = None
        _static["cpu"] = name or platform.processor() or None
    return _static["cpu"]


def gpu_names():
    if "gpu" not in _static:
        out = ps("Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }", 10)
        _static["gpu"] = [x.strip() for x in out.splitlines() if x.strip()]
    return _static["gpu"]


def _num(s):
    return float(str(s).replace(",", "."))


def gpu_util():
    """GPU utilisation from the Windows 'GPU Engine' performance counters (same source as Task Manager)."""
    if not WIN:
        return None
    try:
        r = subprocess.run(["typeperf", r"\GPU Engine(*)\Utilization Percentage", "-sc", "1"],
                           capture_output=True, text=True, timeout=12, creationflags=NOWIN)
        rows = list(csv.reader(io.StringIO(r.stdout)))
        for i, row in enumerate(rows):
            if row and row[0].startswith("(PDH-CSV") and i + 1 < len(rows):
                hdr, val = row, rows[i + 1]
                tot = {}
                for h, v in zip(hdr[1:], val[1:]):
                    m = re.search(r"engtype_(\w+)", h)
                    if not m:
                        continue
                    try:
                        tot[m.group(1)] = tot.get(m.group(1), 0.0) + _num(v)
                    except ValueError:
                        pass
                return round(min(100.0, max(tot.values())), 1) if tot else None
    except Exception:
        pass
    return None


def _gpu_temp():
    exe = shutil.which("nvidia-smi")  # only NVIDIA exposes this; AMD iGPUs do not
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=5, creationflags=NOWIN)
        return float(r.stdout.strip().splitlines()[0])
    except Exception:
        return None


def _cpu_temp():
    """ACPI thermal zone (many PCs do not expose it, some need admin rights)."""
    out = ps("(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop | "
             "Select-Object -First 1).CurrentTemperature", 8)
    try:
        t = float(out) / 10.0 - 273.15
        return round(t, 1) if 0 < t < 120 else None
    except ValueError:
        return None


class Monitor:
    """Polls the slow sensors (GPU, temperatures) only while a screen needs them."""

    def __init__(self):
        self.on = False
        self.t = None
        self.d = {"gpu": None, "gpu_temp": None, "cpu_temp": None}
        self._cpu_temp_ok = None

    def start(self):
        self.on = True
        if self.t and self.t.is_alive():
            return
        psutil.cpu_percent(None)
        self.t = threading.Thread(target=self._run, daemon=True)
        self.t.start()

    def stop(self):
        self.on = False

    def _run(self):
        while self.on:
            self.d["gpu"] = gpu_util()
            self.d["gpu_temp"] = _gpu_temp()
            if self._cpu_temp_ok is not False:
                ct = _cpu_temp()
                self._cpu_temp_ok = ct is not None
                self.d["cpu_temp"] = ct
            for _ in range(30):
                if not self.on:
                    break
                time.sleep(0.1)


MON = Monitor()


def snapshot():
    vm = psutil.virtual_memory()
    try:
        du = psutil.disk_usage((os.environ.get("SystemDrive", "C:") + "\\") if WIN else "/")
        disk = {"free": du.free, "total": du.total}
    except Exception:
        disk = None
    return {
        "cpu": psutil.cpu_percent(None),
        "ram": {"percent": vm.percent, "used": vm.used, "total": vm.total},
        "disk": disk,
        "uptime": int(time.time() - psutil.boot_time()),
        "cpu_name": cpu_name(),
        "gpu_names": gpu_names(),
        "gpu": MON.d["gpu"],
        "gpu_temp": MON.d["gpu_temp"],
        "cpu_temp": MON.d["cpu_temp"],
    }
