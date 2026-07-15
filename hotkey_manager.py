"""AIA - Global hotkey manager.

Hotkey callbacks run on the keyboard library's thread; they emit Qt signals
so all real work happens on the Qt main thread.
"""
import logging

import keyboard
from PyQt6.QtCore import QObject, pyqtSignal

import win_utils

log = logging.getLogger("aia.hotkeys")


class HotkeyManager(QObject):
    # Emits the feature name: 'rewrite', 'spellcheck', 'translate', 'ocr_translate'
    feature_triggered = pyqtSignal(str)
    toggle_all_triggered = pyqtSignal()

    FEATURES = ("rewrite", "spellcheck", "translate", "ocr_translate")

    def __init__(self, config):
        super().__init__()
        self.config = config
        self._handles = []

    def register_all(self):
        self.unregister_all()
        for feature in self.FEATURES:
            if not self.config.feature_enabled(feature):
                continue
            hotkey = self.config.feature_hotkey(feature)
            if not hotkey:
                continue
            # suppress=True: AIA takes priority — the hotkey is swallowed
            # and NOT forwarded to the foreground app, so apps with the
            # same shortcut never see it (and can't clear the selection).
            handle = keyboard.add_hotkey(
                hotkey, self._on_feature, args=(feature,), suppress=True
            )
            self._handles.append(handle)
            log.info("Registered %s -> %s (suppressed)", hotkey, feature)

        if self.config.feature_enabled("toggle_all"):
            hotkey = self.config.feature_hotkey("toggle_all")
            if hotkey:
                handle = keyboard.add_hotkey(
                    hotkey, self.toggle_all_triggered.emit, suppress=True
                )
                self._handles.append(handle)
                log.info("Registered %s -> toggle_all (suppressed)", hotkey)

    def unregister_all(self):
        for handle in self._handles:
            try:
                keyboard.remove_hotkey(handle)
            except (KeyError, ValueError):
                pass
        self._handles = []

    def _on_feature(self, feature):
        """Runs on keyboard thread — keep it minimal."""
        if not self.config.enabled:
            return
        if win_utils.is_ignored_app(self.config.ignore_list()):
            log.debug("Foreground app is in ignore list, skipping %s", feature)
            return
        self.feature_triggered.emit(feature)
