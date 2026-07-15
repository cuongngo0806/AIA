"""AIA — AI Assistant for Windows.

Global hotkeys:
    F1  Rewrite / improve selected text
    F3  Spell check selected text
    F4  Translate selected text (auto-detect language)
    F5  Capture screen region, OCR, and translate
    F10 Enable / disable all hotkeys
"""
import logging
import os
import sys
import threading

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QApplication, QMessageBox

import win_utils
from config_manager import ConfigManager, APP_DIR
from kiro_client import KiroClient, KiroApiError
from hotkey_manager import HotkeyManager
from ocr_engine import OCREngine
import text_capture
from ui.system_tray import SystemTray
from ui.popup_window import PopupWindow
from ui.settings_window import SettingsWindow
from ui.region_selector import RegionSelector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
log = logging.getLogger("aia")


class Worker(QObject):
    """Runs an AI call in a background thread and reports back on the Qt thread."""

    finished = pyqtSignal(str, str, str)  # feature, original, result
    failed = pyqtSignal(str)              # error message

    def run_async(self, feature, original, func, *args):
        def _target():
            try:
                result = func(*args)
                self.finished.emit(feature, original, result)
            except KiroApiError as e:
                self.failed.emit(str(e))
            except Exception as e:  # noqa: BLE001 — surface anything to the user
                log.exception("Worker error")
                self.failed.emit(f"Unexpected error: {e}")

        threading.Thread(target=_target, daemon=True).start()


class AIAApp(QObject):
    def __init__(self):
        super().__init__()
        self.config = ConfigManager()
        self.client = KiroClient(self.config)
        self.ocr = OCREngine(self.config)

        # UI
        self.tray = SystemTray(APP_DIR)
        self.tray.settings_requested.connect(self.open_settings)
        self.tray.toggle_requested.connect(self.toggle_enabled)
        self.tray.exit_requested.connect(self.quit)
        self.tray.set_enabled_state(self.config.enabled)

        self.region_selector = RegionSelector()
        self.region_selector.region_selected.connect(self.on_region_selected)

        self._popup = None  # keep reference to active popup

        # Worker
        self.worker = Worker()
        self.worker.finished.connect(self.on_result)
        self.worker.failed.connect(self.on_error)

        # Hotkeys
        self.hotkeys = HotkeyManager(self.config)
        self.hotkeys.feature_triggered.connect(self.on_feature)
        self.hotkeys.toggle_all_triggered.connect(self.toggle_enabled)
        self.hotkeys.register_all()

        # First-run autostart
        if self.config.get("general.start_with_windows", True):
            win_utils.set_autostart(True)

        if not self.config.api_key():
            self.tray.notify(
                "AIA", "API key not set. Right-click tray icon → Settings."
            )

    # --- Feature dispatch ---------------------------------------------------
    def on_feature(self, feature):
        if feature == "ocr_translate":
            self.region_selector.start()
            return

        text = text_capture.capture_selected_text()
        if not text.strip():
            self.tray.notify("AIA", "No text selected.")
            return

        # Quick feedback — free models can take several seconds to respond.
        self.tray.notify("AIA", "Processing…", ms=1500)

        if feature == "rewrite":
            lang = self.config.get("features.rewrite.language", "auto")
            self.worker.run_async(feature, text, self.client.rewrite, text, lang)
        elif feature == "spellcheck":
            explain = self.config.get("features.spellcheck.explain_errors", False)
            preview = self.config.replace_mode() == "preview"
            lang = self.config.get("features.spellcheck.language", "auto")
            # Only use explain format in preview mode (it isn't replace-safe)
            self.worker.run_async(
                feature, text, self.client.spellcheck, text, explain and preview, lang
            )
        elif feature == "translate":
            lang = self.config.get("features.translate.target_language", "vi")
            self.worker.run_async(feature, text, self.client.translate, text, lang)

    def on_region_selected(self, x, y, w, h):
        def _ocr_then_translate():
            text, conf = self.ocr.capture_and_recognize(x, y, w, h)
            threshold = self.config.get("features.ocr_translate.confidence_threshold", 70)
            if not text.strip():
                raise KiroApiError("OCR found no text in the selected region.")
            lang = self.config.get("features.ocr_translate.target_language", "vi")
            translated = self.client.ocr_translate(text, lang)
            if conf < threshold:
                translated += f"\n\n[⚠ OCR confidence {conf:.0f}% — result may be inaccurate]"
            return f"--- OCR text ---\n{text}\n\n--- Translation ---\n{translated}"

        if not self.ocr.is_available():
            self.on_error(
                "Tesseract OCR not found. Install it and set the path in Settings."
            )
            return
        self.worker.run_async("ocr_translate", "", _ocr_then_translate)

    # --- Results --------------------------------------------------------------
    def on_result(self, feature, original, result):
        auto = self.config.replace_mode() == "auto"
        replaceable = feature in ("rewrite", "spellcheck", "translate")

        if auto and replaceable:
            text_capture.replace_text(result)
            return

        names = {
            "rewrite": "Rewrite",
            "spellcheck": "Spell check",
            "translate": "Translate",
            "ocr_translate": "OCR Translate",
        }
        hotkey = self.config.feature_hotkey(feature).upper()
        title = f"AIA — {names.get(feature, feature)}" + (f" ({hotkey})" if hotkey else "")
        self._popup = PopupWindow(
            title=title,
            show_original=bool(original) and self.config.get("general.popup_show_original", True),
            allow_apply=replaceable,
        )
        if replaceable:
            self._popup.apply_requested.connect(text_capture.replace_text)
        self._popup.show_result(original, result)

    def on_error(self, message):
        # Tray toasts are easy to miss — show errors in a visible popup too.
        self.tray.notify("AIA — Error", message, ms=4000)
        self._popup = PopupWindow(
            title="AIA — Error", show_original=False, allow_apply=False
        )
        self._popup.show_result("", message)

    # --- Tray actions --------------------------------------------------------
    def toggle_enabled(self):
        enabled = self.config.toggle_enabled()
        self.tray.set_enabled_state(enabled)
        if self.config.get("general.notify_on_toggle", True):
            self.tray.notify("AIA", "Enabled" if enabled else "Disabled")

    def open_settings(self):
        # Suspend global hotkeys so key presses can be captured in the dialog
        self.hotkeys.unregister_all()
        dlg = SettingsWindow(self.config, self.client)
        dlg.exec()
        self.hotkeys.register_all()

    def quit(self):
        # Hide the tray icon immediately so exit feels instant.
        self.tray.hide()
        # NOTE: deliberately do NOT call keyboard.remove_hotkey() here — unhooking
        # Windows keyboard hooks from the Qt thread can block for seconds.
        # os._exit() in main() tears everything down instantly.
        QApplication.quit()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("AIA")

    # Single-instance guard
    from PyQt6.QtCore import QLockFile, QDir
    lock = QLockFile(QDir.tempPath() + "/aia.lock")
    if not lock.tryLock(100):
        QMessageBox.warning(None, "AIA", "AIA is already running (check the system tray).")
        return 1

    aia = AIAApp()  # noqa: F841 — must stay alive
    rc = app.exec()
    lock.unlock()
    # Force-exit: skips slow teardown of the 'keyboard' hook thread and any
    # worker threads still waiting on network timeouts. OS releases the
    # keyboard hook automatically when the process dies.
    os._exit(rc)


if __name__ == "__main__":
    main()
