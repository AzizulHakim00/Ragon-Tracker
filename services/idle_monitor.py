import ctypes
from ctypes import wintypes
import time

user32 = ctypes.windll.user32

class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwTime", wintypes.DWORD)
    ]

user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetLastInputInfo.restype = wintypes.BOOL
ctypes.windll.kernel32.GetTickCount.restype = wintypes.DWORD

def get_idle_duration_seconds():
    """
    Returns the number of seconds since the last user input (mouse or keyboard).
    """
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if user32.GetLastInputInfo(ctypes.byref(lii)):
        # GetTickCount returns milliseconds since system start
        millis = (ctypes.windll.kernel32.GetTickCount() - lii.dwTime) & 0xffffffff
        return millis / 1000.0
    return 0.0

if __name__ == "__main__":
    # Test script
    for _ in range(5):
        print(f"Idle for: {get_idle_duration_seconds():.1f} s")
        time.sleep(1)
