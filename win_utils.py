"""AIA - Utility helpers: foreground process detection, Windows autostart."""
import logging
import os
import sys

log = logging.getLogger("aia.utils")

APP_NAME = "AIA"


# --- Foreground process detection ------------------------------------------

def get_foreground_process_name():
    """Return the executable name of the current foreground window, or ''."""
    try:
        import win32gui
        import win32process
        import psutil

        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return ""
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        if pid <= 0:
            return ""
        return psutil.Process(pid).name()
    except Exception as e:
        log.debug("get_foreground_process_name failed: %s", e)
        return ""


def is_ignored_app(ignore_list):
    name = get_foreground_process_name().lower()
    return bool(name) and name in ignore_list


# --- Windows autostart via registry -----------------------------------------

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _launch_command():
    if getattr(sys, 'frozen', False):
        return f'"{sys.executable}"'
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    return f'"{sys.executable}" "{script}"'


def set_autostart(enable):
    """Enable/disable start with Windows. Returns True on success."""
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE)
        if enable:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _launch_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except OSError as e:
        log.error("set_autostart failed: %s", e)
        return False


def is_autostart_enabled():
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ)
        try:
            winreg.QueryValueEx(key, APP_NAME)
            return True
        except FileNotFoundError:
            return False
        finally:
            winreg.CloseKey(key)
    except OSError:
        return False
