"""Bluetooth audio devices, default audio output and XInput controllers (all real OS data)."""
import ctypes
import json
import sys

from .sysinfo import ps

WIN = sys.platform == "win32"

_BT_PS = r"""
$out=@()
Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue |
 Where-Object { $_.InstanceId -like 'BTHENUM\DEV_*' -or $_.InstanceId -like 'BTHLE\DEV_*' } |
 ForEach-Object {
  $id=$_.InstanceId
  $b=(Get-PnpDeviceProperty -InstanceId $id -KeyName '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' -ErrorAction SilentlyContinue).Data
  $c=(Get-PnpDeviceProperty -InstanceId $id -KeyName '{83DA6326-97A6-4088-9453-A1923F573B29} 15' -ErrorAction SilentlyContinue).Data
  $out += [pscustomobject]@{name=$_.FriendlyName;status=[string]$_.Status;connected=$c;battery=$b}
 }
$out | ConvertTo-Json -Compress
"""


def bluetooth_devices():
    """Paired Bluetooth devices. Battery is shown only when Windows reports it; charging is never
    exposed by Windows for Bluetooth earbuds, so it is always reported as unavailable."""
    out = ps(_BT_PS, 25)
    try:
        data = json.loads(out) if out else []
    except ValueError:
        data = []
    if isinstance(data, dict):
        data = [data]
    seen, res = set(), []
    for d in data:
        n = (d.get("name") or "").strip()
        if not n or n in seen:
            continue
        seen.add(n)
        bat = d.get("battery")
        conn = d.get("connected")
        res.append({
            "name": n,
            "connected": bool(conn) if conn is not None else None,
            "battery": int(bat) if isinstance(bat, (int, float)) else None,
        })
    return res


def default_output():
    if not WIN:
        return None
    try:
        from pycaw.pycaw import AudioUtilities
        d = AudioUtilities.GetSpeakers()
        n = getattr(d, "FriendlyName", None)
        if n:
            return n
        for x in AudioUtilities.GetAllDevices():
            if x.id == d.GetId():
                return x.FriendlyName
    except Exception:
        pass
    return None


def volume_key(direction):
    """Press the real Windows volume keys (+/-)."""
    if not WIN:
        return False
    vk = 0xAF if direction > 0 else 0xAE
    for _ in range(5):
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
    return True


class _Pad(ctypes.Structure):
    _fields_ = [("buttons", ctypes.c_ushort), ("lt", ctypes.c_ubyte), ("rt", ctypes.c_ubyte),
                ("lx", ctypes.c_short), ("ly", ctypes.c_short), ("rx", ctypes.c_short), ("ry", ctypes.c_short)]


class _State(ctypes.Structure):
    _fields_ = [("packet", ctypes.c_ulong), ("pad", _Pad)]


class _Batt(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ubyte), ("level", ctypes.c_ubyte)]


_LEVEL = {0: "Empty", 1: "Low", 2: "Medium", 3: "Full"}


def xinput_controllers():
    """XInput controllers (Xbox-style, or DualSense through a mapper). XInput reports a battery
    LEVEL (Empty/Low/Medium/Full), never a percentage."""
    if not WIN:
        return []
    x = None
    for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
        try:
            x = getattr(ctypes.windll, dll)
            break
        except OSError:
            continue
    if x is None:
        return []
    out = []
    for i in range(4):
        st = _State()
        if x.XInputGetState(i, ctypes.byref(st)) != 0:
            continue
        b = _Batt()
        battery, conn = None, "Unknown"
        try:
            if x.XInputGetBatteryInformation(i, 0, ctypes.byref(b)) == 0:
                if b.type == 1:
                    conn = "Wired"
                elif b.type in (2, 3):
                    conn = "Wireless"
                    battery = _LEVEL.get(b.level)
        except Exception:
            pass
        out.append({"slot": i + 1, "connection": conn, "battery": battery})
    return out
