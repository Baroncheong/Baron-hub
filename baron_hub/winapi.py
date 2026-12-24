"""Thin ctypes wrappers around the Windows APIs Baron Hub needs.

Everything here is a no-op (or returns an empty result) on other systems so
the rest of the app and the tests can run anywhere.
"""

from __future__ import annotations

import ctypes
import subprocess
import sys
import uuid
from dataclasses import dataclass

IS_WINDOWS = sys.platform == "win32"
CREATE_NO_WINDOW = 0x08000000

# --------------------------------------------------------------------------
# Windows 11 power mode (the slider in Settings > System > Power)
# --------------------------------------------------------------------------
POWER_MODES = {
    "best_efficiency": "961cc777-2547-4f9d-8174-7d86181b8a7a",
    # Windows has no overlay for the middle "Balanced" position.
    "balanced": "00000000-0000-0000-0000-000000000000",
    "best_performance": "ded574b5-45a0-4f42-8737-46345c09c238",
}
BALANCED_PLAN = "381b4222-f694-41f0-9685-ff5bb260df2e"


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, text: str) -> "GUID":
        u = uuid.UUID(text)
        g = cls()
        g.Data1, g.Data2, g.Data3 = u.fields[0], u.fields[1], u.fields[2]
        for i, b in enumerate(u.bytes[8:]):
            g.Data4[i] = b
        return g

    def __str__(self) -> str:
        tail = bytes(self.Data4)
        return str(uuid.UUID(fields=(self.Data1, self.Data2, self.Data3, tail[0], tail[1], int.from_bytes(tail[2:], "big"))))


def set_power_mode(mode: str) -> bool:
    """Switch the Windows power mode. Needs the Balanced power plan active,
    which is the Windows 11 default; we switch to it first if needed."""
    if not IS_WINDOWS or mode not in POWER_MODES:
        return False
    subprocess.run(["powercfg", "/setactive", BALANCED_PLAN], creationflags=CREATE_NO_WINDOW, check=False)
    powrprof = ctypes.WinDLL("powrprof")
    if powrprof.PowerSetActiveOverlayScheme(GUID.from_str(POWER_MODES[mode])) != 0:
        return False
    return get_power_mode() == mode


def get_power_mode() -> str | None:
    if not IS_WINDOWS:
        return None
    guid = GUID()
    powrprof = ctypes.WinDLL("powrprof")
    if powrprof.PowerGetEffectiveOverlayScheme(ctypes.byref(guid)) != 0:
        return None
    current = str(guid)
    return next((name for name, g in POWER_MODES.items() if g == current), None)


# --------------------------------------------------------------------------
# Display refresh rate
# --------------------------------------------------------------------------
class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", ctypes.c_wchar * 32),
        ("dmSpecVersion", ctypes.c_uint16),
        ("dmDriverVersion", ctypes.c_uint16),
        ("dmSize", ctypes.c_uint16),
        ("dmDriverExtra", ctypes.c_uint16),
        ("dmFields", ctypes.c_uint32),
        ("dmPositionX", ctypes.c_int32),
        ("dmPositionY", ctypes.c_int32),
        ("dmDisplayOrientation", ctypes.c_uint32),
        ("dmDisplayFixedOutput", ctypes.c_uint32),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", ctypes.c_wchar * 32),
        ("dmLogPixels", ctypes.c_uint16),
        ("dmBitsPerPel", ctypes.c_uint32),
        ("dmPelsWidth", ctypes.c_uint32),
        ("dmPelsHeight", ctypes.c_uint32),
        ("dmDisplayFlags", ctypes.c_uint32),
        ("dmDisplayFrequency", ctypes.c_uint32),
        ("dmICMMethod", ctypes.c_uint32),
        ("dmICMIntent", ctypes.c_uint32),
        ("dmMediaType", ctypes.c_uint32),
        ("dmDitherType", ctypes.c_uint32),
        ("dmReserved1", ctypes.c_uint32),
        ("dmReserved2", ctypes.c_uint32),
        ("dmPanningWidth", ctypes.c_uint32),
        ("dmPanningHeight", ctypes.c_uint32),
    ]


class DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("DeviceName", ctypes.c_wchar * 32),
        ("DeviceString", ctypes.c_wchar * 128),
        ("StateFlags", ctypes.c_uint32),
        ("DeviceID", ctypes.c_wchar * 128),
        ("DeviceKey", ctypes.c_wchar * 128),
    ]


ENUM_CURRENT_SETTINGS = -1
DISPLAY_DEVICE_ATTACHED_TO_DESKTOP = 0x1
DM_DISPLAYFREQUENCY = 0x400000
CDS_UPDATEREGISTRY = 0x1


@dataclass
class Display:
    device: str  # e.g. \\.\DISPLAY1
    name: str  # adapter description
    width: int
    height: int
    hz: int
    supported_hz: list[int]


def list_displays() -> list[Display]:
    if not IS_WINDOWS:
        return []
    user32 = ctypes.windll.user32
    out: list[Display] = []
    i = 0
    while True:
        dd = DISPLAY_DEVICEW()
        dd.cb = ctypes.sizeof(dd)
        if not user32.EnumDisplayDevicesW(None, i, ctypes.byref(dd), 0):
            break
        i += 1
        if not dd.StateFlags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP:
            continue
        cur = DEVMODEW()
        cur.dmSize = ctypes.sizeof(cur)
        if not user32.EnumDisplaySettingsW(dd.DeviceName, ENUM_CURRENT_SETTINGS, ctypes.byref(cur)):
            continue
        rates: set[int] = set()
        j = 0
        while True:
            dm = DEVMODEW()
            dm.dmSize = ctypes.sizeof(dm)
            if not user32.EnumDisplaySettingsW(dd.DeviceName, j, ctypes.byref(dm)):
                break
            j += 1
            if (dm.dmPelsWidth, dm.dmPelsHeight) == (cur.dmPelsWidth, cur.dmPelsHeight):
                rates.add(dm.dmDisplayFrequency)
        out.append(Display(dd.DeviceName, dd.DeviceString, cur.dmPelsWidth, cur.dmPelsHeight,
                           cur.dmDisplayFrequency, sorted(rates)))
    return out


def pick_refresh(supported: list[int], wanted: str | int) -> int | None:
    """'max', 'min', or a number (highest supported rate not above it)."""
    rates = sorted(r for r in supported if r > 1)
    if not rates:
        return None
    if wanted == "max":
        return rates[-1]
    if wanted == "min":
        return rates[0]
    try:
        target = int(wanted)
    except (TypeError, ValueError):
        return None
    below = [r for r in rates if r <= target]
    return below[-1] if below else rates[0]


def set_refresh(device: str, hz: int) -> bool:
    if not IS_WINDOWS:
        return False
    user32 = ctypes.windll.user32
    dm = DEVMODEW()
    dm.dmSize = ctypes.sizeof(dm)
    if not user32.EnumDisplaySettingsW(device, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        return False
    if dm.dmDisplayFrequency == hz:
        return True
    dm.dmDisplayFrequency = hz
    dm.dmFields = DM_DISPLAYFREQUENCY
    return user32.ChangeDisplaySettingsExW(device, ctypes.byref(dm), None, CDS_UPDATEREGISTRY, None) == 0


# --------------------------------------------------------------------------
# Recycle bin
# --------------------------------------------------------------------------
class SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("i64Size", ctypes.c_int64), ("i64NumItems", ctypes.c_int64)]


def recycle_bin_size() -> int:
    if not IS_WINDOWS:
        return 0
    info = SHQUERYRBINFO()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return 0
    return int(info.i64Size)


def empty_recycle_bin() -> bool:
    if not IS_WINDOWS:
        return False
    # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND
    result = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
    return result in (0, -2147418113)  # S_OK, or E_UNEXPECTED when already empty


def is_admin() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def relaunch_as_admin(args: list[str]) -> bool:
    """Start Baron Hub again with administrator rights (shows the Windows
    UAC prompt). True if the new copy started; the caller should then quit."""
    if not IS_WINDOWS:
        return False
    if getattr(sys, "frozen", False):
        exe, params = sys.executable, args
    else:
        exe, params = sys.executable, ["-m", "baron_hub", *args]
    line = subprocess.list2cmdline(params)
    try:
        return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, line, None, 1) > 32
    except OSError:
        return False


def system_language() -> str:
    """'zh_Hant', 'zh_Hans' or 'en', from the Windows display language."""
    tag = ""
    if IS_WINDOWS:
        try:
            buf = ctypes.create_unicode_buffer(85)
            if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
                tag = buf.value
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            ui = {0x0404: "zh-TW", 0x0C04: "zh-HK", 0x1404: "zh-MO", 0x0804: "zh-CN", 0x1004: "zh-SG"}.get(lang_id)
            if ui or not tag.lower().startswith("zh"):
                tag = ui or ("en" if (lang_id & 0x3FF) != 0x04 else tag)
        except (AttributeError, OSError):
            pass
    else:
        import locale
        tag = (locale.getlocale()[0] or "")
    return language_from_tag(tag)


def language_from_tag(tag: str) -> str:
    t = tag.replace("_", "-").lower()
    if not t.startswith("zh"):
        return "en"
    if any(x in t for x in ("hans", "-cn", "-sg", "-my")):
        return "zh_Hans"
    return "zh_Hant"


# --- title bar colour (Windows 11) ------------------------------------------
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_BORDER_COLOR = 34
DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36


def colorref(hex_colour: str) -> int:
    """'#rrggbb' -> Windows COLORREF (0x00bbggrr)."""
    h = hex_colour.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def style_title_bar(window, dark: bool, caption: str, text: str) -> bool:
    """Paint a Tk window's title bar in the app's own colours, so there is no
    black (or white) strip above the app. Minimise, maximise, close, dragging
    and snapping stay Windows' own. Windows 11 only; older Windows ignores it."""
    if not IS_WINDOWS:
        return False
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dwm = ctypes.windll.dwmapi

        def put(attr, value):
            v = ctypes.c_int(value)
            return dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v)) == 0

        put(DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)
        ok = put(DWMWA_CAPTION_COLOR, colorref(caption))
        put(DWMWA_TEXT_COLOR, colorref(text))
        put(DWMWA_BORDER_COLOR, colorref(caption))
        return ok
    except Exception:
        return False


# --- one copy at a time, and "open again" brings it to the front -----------
MUTEX_NAME = "Local\\BaronHubSingleton"
SHOW_EVENT_NAME = "Local\\BaronHubShow"
# Everyone may use these objects, even when Baron Hub runs as admin and is
# opened again as a normal user (otherwise Windows denies access).
_OPEN_SDDL = "D:(A;;GA;;;WD)S:(ML;;NW;;;LW)"


class _SA(ctypes.Structure):
    _fields_ = [("nLength", ctypes.c_ulong), ("lpSecurityDescriptor", ctypes.c_void_p),
                ("bInheritHandle", ctypes.c_int)]


def _kernel32():
    k = ctypes.windll.kernel32
    k.CreateMutexW.restype = ctypes.c_void_p
    k.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    k.CreateEventW.restype = ctypes.c_void_p
    k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    k.OpenEventW.restype = ctypes.c_void_p
    k.OpenEventW.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p]
    k.SetEvent.argtypes = [ctypes.c_void_p]
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    return k


def _open_sa():
    sd = ctypes.c_void_p()
    adv = ctypes.windll.advapi32
    if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(_OPEN_SDDL, 1, ctypes.byref(sd), None):
        return None
    sa = _SA(ctypes.sizeof(_SA), sd, 0)
    return sa


_held: list = []  # keep handles (and the security descriptor) alive for the app's life


def claim_single_instance() -> bool:
    """True if this is the only Baron Hub. Also creates the "show" signal
    the running copy listens for."""
    k = _kernel32()
    sa = _open_sa()
    sa_ref = ctypes.byref(sa) if sa else None
    handle = k.CreateMutexW(sa_ref, False, MUTEX_NAME)
    err = k.GetLastError()
    if err == 183 or (not handle and err == 5):  # already exists / exists but owned by an admin copy
        if handle:
            k.CloseHandle(handle)
        return False
    event = k.CreateEventW(sa_ref, False, False, SHOW_EVENT_NAME)
    _held.extend([handle, event, sa])
    return True


def ask_running_copy_to_show() -> bool:
    """Called by a second start: tell the running copy to come to the front."""
    k = _kernel32()
    event = k.OpenEventW(0x0002, False, SHOW_EVENT_NAME)  # EVENT_MODIFY_STATE
    if not event:
        return False
    try:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        return bool(k.SetEvent(event))
    finally:
        k.CloseHandle(event)


def show_requested() -> bool:
    """Polled by the running copy: was it opened again?"""
    if not IS_WINDOWS or len(_held) < 2 or not _held[1]:
        return False
    return _kernel32().WaitForSingleObject(_held[1], 0) == 0
