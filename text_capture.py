"""AIA - Text capture and replacement via clipboard simulation."""
import logging
import time

import pyperclip
import keyboard

log = logging.getLogger("aia.capture")

_MODIFIERS = ("ctrl", "shift", "alt", "left windows", "right windows")


def _wait_keys_released(timeout=1.0):
    """Wait until the user releases all modifier keys.

    If a hotkey like ctrl+shift+t is still physically held when we send
    Ctrl+C, the target app receives ctrl+shift+c instead and copies nothing.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if not any(keyboard.is_pressed(m) for m in _MODIFIERS):
                return
        except (KeyError, ValueError):
            return
        time.sleep(0.02)


def _force_release_modifiers():
    """Send key-up for any modifier the keyboard lib still considers pressed.

    Safety net for stuck modifier state that would corrupt the synthetic
    Ctrl+C / Ctrl+V.
    """
    for m in ("ctrl", "shift", "alt", "windows"):
        try:
            keyboard.release(m)
        except (KeyError, ValueError):
            pass


def capture_selected_text(timeout=0.8):
    """Capture currently selected text using Ctrl+C simulation.

    Preserves and restores the previous clipboard content.
    Returns '' if nothing was selected.
    """
    old_clipboard = ""
    try:
        old_clipboard = pyperclip.paste()
    except pyperclip.PyperclipException:
        pass

    # Use sentinel to detect whether copy actually happened.
    # NOTE: must NOT contain \x00 — Windows clipboard truncates at NUL,
    # which made the sentinel read back as "" and broke detection.
    sentinel = "__AIA_SENTINEL_1f9c3d__"
    try:
        pyperclip.copy(sentinel)
    except pyperclip.PyperclipException:
        return ""

    # Wait for the hotkey's modifier keys to be physically released,
    # otherwise the synthetic Ctrl+C arrives as Ctrl+Alt+C / Ctrl+Shift+C.
    _wait_keys_released()
    _force_release_modifiers()
    time.sleep(0.05)
    keyboard.send("ctrl+c")

    # Poll clipboard until it changes or timeout; retry Ctrl+C once halfway.
    deadline = time.time() + timeout
    retried = False
    text = sentinel
    while time.time() < deadline:
        time.sleep(0.03)
        try:
            text = pyperclip.paste()
        except pyperclip.PyperclipException:
            continue
        if text != sentinel:
            break
        if not retried and time.time() > deadline - timeout / 2:
            retried = True
            keyboard.send("ctrl+c")

    # Restore old clipboard
    try:
        pyperclip.copy(old_clipboard)
    except pyperclip.PyperclipException:
        pass

    if text == sentinel:
        log.debug("No selection captured")
        return ""
    return text


def replace_text(new_text):
    """Paste new_text over the current selection via Ctrl+V simulation."""
    old_clipboard = ""
    try:
        old_clipboard = pyperclip.paste()
    except pyperclip.PyperclipException:
        pass

    pyperclip.copy(new_text)
    _wait_keys_released()
    _force_release_modifiers()
    time.sleep(0.05)
    keyboard.send("ctrl+v")
    time.sleep(0.15)

    # Restore old clipboard
    try:
        pyperclip.copy(old_clipboard)
    except pyperclip.PyperclipException:
        pass


def copy_to_clipboard(text):
    try:
        pyperclip.copy(text)
        return True
    except pyperclip.PyperclipException:
        return False
