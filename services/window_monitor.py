import ctypes
import psutil
from ctypes import wintypes
import time
import re

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]

def get_active_window_info():
    """
    Returns (app_name, process_name, window_title, website_domain)
    """
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None, None, None, None

    # Get window title
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    window_title = buf.value

    # Get process ID
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    
    app_name = "Unknown"
    process_name = "Unknown"
    website_domain = ""

    try:
        process = psutil.Process(pid.value)
        process_name = process.name()
        
        # Friendly app name mapping
        app_name = process_name.replace(".exe", "").title()
        
        # Website detection for common browsers
        if process_name.lower() in ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"]:
            # Example title: "Stack Overflow - Google Chrome"
            # Attempt to extract website from title
            parts = window_title.split(" - ")
            if len(parts) >= 2:
                # The site title is usually the first part, browser name is the last
                page_title = " - ".join(parts[:-1])
                # Best effort to extract a plausible domain or site name from title
                # E.g. "Something - GitHub - Google Chrome" -> "GitHub"
                # A simple approach: use the whole page title for now if we can't be sure
                website_domain = page_title
            else:
                website_domain = window_title
                
    except psutil.NoSuchProcess:
        pass
    except Exception as e:
        print(f"Error getting process info: {e}")

    return app_name, process_name, window_title, website_domain

if __name__ == "__main__":
    # Test script
    for _ in range(5):
        print(get_active_window_info())
        time.sleep(2)
