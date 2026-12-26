"""Heavy work pauses while the laptop runs on a low battery, and carries on by itself once it is charged or plugged in."""

import ctypes
import sys
import time

LOW = 20  # percent; at this level or below nothing heavy runs, unless the laptop is plugged in


def battery() -> int | None:
    """Charge in percent, or None when it does not matter: plugged in, no battery, or outside Windows."""
    if sys.platform != "win32":
        return None

    class Status(ctypes.Structure):
        _fields_ = [("line", ctypes.c_byte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("left", ctypes.c_ulong), ("full", ctypes.c_ulong)]

    s = Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)) or s.percent > 100 or s.line == 1:
        return None
    return int(s.percent)


def wait_for_battery(read=battery, rest=time.sleep) -> bool:
    """Returns at once with enough charge. Otherwise waits, looking every 30 seconds. True if it had to wait."""
    waited = False
    while (level := read()) is not None and level <= LOW:
        if not waited:
            print(f"battery at {level}%: paused until it is above {LOW}% or plugged in", flush=True)
        waited = True
        rest(30)
    if waited:
        print("power is back: carrying on", flush=True)
    return waited
