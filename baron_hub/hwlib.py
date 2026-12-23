"""Built-in hardware sensors: CPU temperature, power, fans and clocks.

Uses LibreHardwareMonitorLib (MPL-2.0) through the HardwareMonitor Python
package (BSD-3), which ships the library's DLLs and loads them with
pythonnet. No second app needs to be running.

Windows only lets programs read these sensors with a kernel driver, so two
things are needed, and the app explains both on the live page:
  * Baron Hub running as administrator;
  * the free PawnIO driver installed once (used by LibreHardwareMonitor).
Without them, Baron Hub falls back to LibreHardwareMonitor's web server if
it happens to be running, and otherwise shows what Windows allows.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import threading

from baron_hub import winapi
from baron_hub.sensors import Sensor

log = logging.getLogger(__name__)

PAWNIO_URL = "https://pawnio.eu/"
PAWNIO_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO"

# LibreHardwareMonitor's sensor type names -> the category names its web
# server uses, so both sources look the same to the rest of the app.
CATEGORY = {
    "Temperature": "Temperatures", "Power": "Powers", "Fan": "Fans", "Clock": "Clocks",
    "Voltage": "Voltages", "Current": "Currents", "Load": "Load", "Control": "Controls",
    "Level": "Levels", "Data": "Data", "SmallData": "Data", "Throughput": "Throughput",
    "Energy": "Energy", "Factor": "Factors", "Frequency": "Frequencies", "TimeSpan": "Times",
}
UNIT = {
    "Temperatures": "{:.1f} °C", "Powers": "{:.1f} W", "Fans": "{:.0f} RPM", "Clocks": "{:.0f} MHz",
    "Voltages": "{:.3f} V", "Currents": "{:.2f} A", "Load": "{:.1f} %", "Controls": "{:.0f} %",
    "Levels": "{:.0f} %", "Energy": "{:.0f} mWh", "Frequencies": "{:.1f} Hz",
}


def pawnio_installed() -> bool:
    if not winapi.IS_WINDOWS:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PAWNIO_KEY, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY):
            return True
    except OSError:
        return False


def install_pawnio() -> None:
    """Open a console that installs PawnIO with winget (Windows asks for
    permission). Falls back to the PawnIO website."""
    try:
        subprocess.Popen(["cmd", "/k", "winget install --id namazso.PawnIO -e --accept-source-agreements"
                          " --accept-package-agreements || winget install PawnIO"],
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
    except OSError:
        import webbrowser
        webbrowser.open(PAWNIO_URL)


def _fmt(category: str, value) -> str:
    if value is None:
        return ""
    try:
        return UNIT.get(category, "{:.2f}").format(float(value))
    except (TypeError, ValueError):
        return str(value)


class HardwareLib:
    """Opened lazily on the polling thread; LibreHardwareMonitor's objects
    must stay on one thread."""

    def __init__(self) -> None:
        self.computer = None
        self.error: str | None = None
        self._lock = threading.Lock()
        self._tried = False

    @staticmethod
    def usable() -> bool:
        return winapi.IS_WINDOWS and winapi.is_admin()

    def _open(self) -> bool:
        if self.computer is not None:
            return True
        if self._tried:
            return False
        self._tried = True
        try:
            logging.getLogger("PyHardwareMonitor").setLevel(logging.ERROR)
            from HardwareMonitor.Util import OpenComputer  # noqa: WPS433 (Windows-only import)
            self.computer = OpenComputer(cpu=True, gpu=True, motherboard=True, memory=True,
                                         controller=True, battery=True)
            return True
        except Exception as exc:  # missing .NET, DLL blocked, etc.
            self.error = f"{type(exc).__name__}: {exc}"
            log.warning("HardwareMonitor unavailable: %s", self.error)
            return False

    def read(self) -> list[Sensor] | None:
        if not self.usable():
            return None
        with self._lock:
            if not self._open():
                return None
            try:
                self.computer.Update()
                out: list[Sensor] = []
                for hw in self.computer.Hardware:
                    self._walk(hw, [str(hw.Name)], out)
                return out
            except Exception as exc:
                self.error = f"{type(exc).__name__}: {exc}"
                return None

    def _walk(self, hw, path: list[str], out: list[Sensor]) -> None:
        for s in hw.Sensors:
            cat = CATEGORY.get(str(s.SensorType), str(s.SensorType))
            if s.Value is None:
                continue
            out.append(Sensor(" / ".join(path), cat, str(s.Name), _fmt(cat, s.Value),
                              _fmt(cat, s.Min), _fmt(cat, s.Max)))
        for sub in hw.SubHardware:
            self._walk(sub, path + [str(sub.Name)], out)

    def close(self) -> None:
        with self._lock:
            if self.computer is not None:
                try:
                    self.computer.Close()
                except Exception:
                    pass
                self.computer = None


if __name__ == "__main__":  # quick check on a real machine: python -m baron_hub.hwlib
    lib = HardwareLib()
    rows = lib.read()
    print("admin:", winapi.is_admin(), "pawnio:", pawnio_installed(), "error:", lib.error)
    for r in rows or []:
        print(f"{r.hardware[:30]:<30} {r.category:<13} {r.name[:28]:<28} {r.value}")
    sys.exit(0 if rows else 1)
