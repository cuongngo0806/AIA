"""AIA - Settings window."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QLabel,
    QLineEdit, QComboBox, QCheckBox, QPushButton, QMessageBox, QSpinBox,
)

import win_utils

LANGUAGES = [
    ("Vietnamese", "vi"),
    ("English", "en"),
    ("Japanese", "ja"),
    ("Korean", "ko"),
    ("Chinese (Simplified)", "zh-CN"),
    ("French", "fr"),
    ("German", "de"),
    ("Spanish", "es"),
]

# OpenRouter free models (suffix :free = no cost). Combo is editable so any
# model ID can be typed manually. Use the Refresh button to fetch the live list
# — OpenRouter removes/adds free models frequently.
FREE_MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "nousresearch/hermes-3-llama-3.1-405b:free",
    "qwen/qwen3-next-80b-a3b-instruct:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "openai/gpt-oss-20b:free",
    "qwen/qwen3-coder:free",
    "tencent/hy3:free",
    "meta-llama/llama-3.2-3b-instruct:free",
]

# (config feature key, display label)
HOTKEY_FEATURES = [
    ("rewrite", "Rewrite"),
    ("spellcheck", "Spell check"),
    ("translate", "Translate"),
    ("ocr_translate", "OCR translate"),
    ("toggle_all", "Enable/Disable all"),
]

# Qt key -> 'keyboard' library key name (non-alphanumeric keys)
QT_KEY_NAMES = {
    Qt.Key.Key_Space: "space",
    Qt.Key.Key_Return: "enter",
    Qt.Key.Key_Enter: "enter",
    Qt.Key.Key_Tab: "tab",
    Qt.Key.Key_Up: "up",
    Qt.Key.Key_Down: "down",
    Qt.Key.Key_Left: "left",
    Qt.Key.Key_Right: "right",
    Qt.Key.Key_Home: "home",
    Qt.Key.Key_End: "end",
    Qt.Key.Key_PageUp: "page up",
    Qt.Key.Key_PageDown: "page down",
    Qt.Key.Key_Insert: "insert",
    Qt.Key.Key_Pause: "pause",
    Qt.Key.Key_Print: "print screen",
}

_MODIFIER_KEYS = {
    Qt.Key.Key_Control, Qt.Key.Key_Shift, Qt.Key.Key_Alt,
    Qt.Key.Key_Meta, Qt.Key.Key_AltGr, Qt.Key.Key_CapsLock,
    Qt.Key.Key_NumLock, Qt.Key.Key_ScrollLock, Qt.Key.Key_unknown,
}


class HotkeyCaptureEdit(QLineEdit):
    """Line edit that records the key combination pressed while focused."""

    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setPlaceholderText("Click here, then press keys… (Backspace = clear)")
        self.setToolTip(
            "Click and press the desired key combination.\n"
            "Backspace/Delete clears (disables the feature). Esc leaves the field."
        )

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        no_mod = mods == Qt.KeyboardModifier.NoModifier

        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete) and no_mod:
            self.clear()
            return
        if key == Qt.Key.Key_Escape and no_mod:
            self.clearFocus()
            return
        if key in _MODIFIER_KEYS:
            return  # wait for a non-modifier key

        name = self._key_name(key, event)
        if not name:
            return
        parts = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("shift")
        if mods & Qt.KeyboardModifier.MetaModifier:
            parts.append("windows")
        parts.append(name)
        self.setText("+".join(parts))

    @staticmethod
    def _key_name(key, event):
        if Qt.Key.Key_F1 <= key <= Qt.Key.Key_F35:
            return f"f{key - Qt.Key.Key_F1 + 1}"
        if key in QT_KEY_NAMES:
            return QT_KEY_NAMES[key]
        if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            return chr(key).lower()
        if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            return chr(key)
        text = event.text()
        if text and text.strip():
            return text.lower()
        return None


class SettingsWindow(QDialog):
    def __init__(self, config, client):
        super().__init__()
        self.config = config
        self.client = client
        self.setWindowTitle("AIA Settings")
        self.setMinimumWidth(480)
        self._build_ui()
        self._load_values()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # --- API group ---
        api_group = QGroupBox("AI Provider (OpenRouter / OpenAI-compatible)")
        api_form = QFormLayout(api_group)
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_edit.setPlaceholderText("sk-or-v1-...")
        api_form.addRow("API key:", self.api_key_edit)
        self.endpoint_edit = QLineEdit()
        api_form.addRow("Endpoint:", self.endpoint_edit)
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.addItems(FREE_MODELS)
        model_row = QHBoxLayout()
        model_row.addWidget(self.model_combo, 1)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setToolTip("Fetch the current list of free models from the provider")
        refresh_btn.clicked.connect(self._on_refresh_models)
        model_row.addWidget(refresh_btn)
        api_form.addRow("Model (free):", model_row)
        test_btn = QPushButton("Test Connection")
        test_btn.clicked.connect(self._on_test)
        api_form.addRow("", test_btn)
        layout.addWidget(api_group)

        # --- Behavior group ---
        gen_group = QGroupBox("Behavior")
        gen_form = QFormLayout(gen_group)
        self.replace_mode_combo = QComboBox()
        self.replace_mode_combo.addItem("Preview (Enter to apply)", "preview")
        self.replace_mode_combo.addItem("Auto replace", "auto")
        gen_form.addRow("Replace mode:", self.replace_mode_combo)
        self.autostart_check = QCheckBox("Start with Windows")
        gen_form.addRow("", self.autostart_check)
        layout.addWidget(gen_group)

        # --- Languages group (per feature) ---
        lang_group = QGroupBox("Languages")
        lang_form = QFormLayout(lang_group)

        def _lang_combo(with_auto):
            combo = QComboBox()
            if with_auto:
                combo.addItem("Auto (keep original language)", "auto")
            for name, code in LANGUAGES:
                combo.addItem(name, code)
            return combo

        self.rewrite_lang_combo = _lang_combo(with_auto=True)
        lang_form.addRow("Rewrite in:", self.rewrite_lang_combo)
        self.spellcheck_lang_combo = _lang_combo(with_auto=True)
        lang_form.addRow("Spell check as:", self.spellcheck_lang_combo)
        self.target_lang_combo = _lang_combo(with_auto=False)
        lang_form.addRow("Translate to:", self.target_lang_combo)
        self.ocr_target_lang_combo = _lang_combo(with_auto=False)
        lang_form.addRow("OCR translate to:", self.ocr_target_lang_combo)
        layout.addWidget(lang_group)

        # --- OCR group ---
        ocr_group = QGroupBox("OCR")
        ocr_form = QFormLayout(ocr_group)
        self.tesseract_path_edit = QLineEdit()
        ocr_form.addRow("Tesseract path:", self.tesseract_path_edit)
        self.ocr_lang_edit = QLineEdit()
        self.ocr_lang_edit.setPlaceholderText("eng+vie")
        ocr_form.addRow("OCR languages:", self.ocr_lang_edit)
        self.conf_spin = QSpinBox()
        self.conf_spin.setRange(0, 100)
        ocr_form.addRow("Min confidence:", self.conf_spin)
        layout.addWidget(ocr_group)

        # --- Hotkeys group (press-to-set) ---
        hk_group = QGroupBox("Hotkeys")
        hk_form = QFormLayout(hk_group)
        self.hotkey_edits = {}
        for key, label in HOTKEY_FEATURES:
            edit = HotkeyCaptureEdit()
            self.hotkey_edits[key] = edit
            hk_form.addRow(f"{label}:", edit)
        hint = QLabel("Click a field and press the key combination (e.g. F1, Ctrl+Shift+T). "
                      "Backspace clears = feature disabled.")
        hint.setWordWrap(True)
        hk_form.addRow("", hint)
        layout.addWidget(hk_group)

        # --- Buttons ---
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        save_btn = QPushButton("Save")
        save_btn.setDefault(True)
        save_btn.clicked.connect(self._on_save)
        btn_row.addWidget(save_btn)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def _load_values(self):
        c = self.config
        self.api_key_edit.setText(c.api_key())
        self.endpoint_edit.setText(c.api_endpoint())
        model = c.api_model()
        idx = self.model_combo.findText(model)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)
        else:
            self.model_combo.setCurrentText(model)

        idx = self.replace_mode_combo.findData(c.replace_mode())
        self.replace_mode_combo.setCurrentIndex(max(0, idx))

        for combo, path, default in (
            (self.rewrite_lang_combo, "features.rewrite.language", "auto"),
            (self.spellcheck_lang_combo, "features.spellcheck.language", "auto"),
            (self.target_lang_combo, "features.translate.target_language", "vi"),
            (self.ocr_target_lang_combo, "features.ocr_translate.target_language", "vi"),
        ):
            idx = combo.findData(c.get(path, default))
            combo.setCurrentIndex(max(0, idx))

        self.autostart_check.setChecked(win_utils.is_autostart_enabled())
        self.tesseract_path_edit.setText(c.get("ocr.tesseract_path", ""))
        self.ocr_lang_edit.setText(c.get("features.ocr_translate.ocr_languages", "eng+vie"))
        self.conf_spin.setValue(int(c.get("features.ocr_translate.confidence_threshold", 70)))

        for key, _ in HOTKEY_FEATURES:
            self.hotkey_edits[key].setText(c.get(f"features.{key}.hotkey", ""))

    def _validate_hotkeys(self):
        """Returns error message or None."""
        import keyboard as kb
        values = {}
        for key, label in HOTKEY_FEATURES:
            hk = self.hotkey_edits[key].text().strip().lower()
            if not hk:
                continue  # empty = feature hotkey disabled
            try:
                kb.parse_hotkey(hk)
            except ValueError:
                return f"Invalid hotkey for {label}: '{hk}'"
            if hk in values:
                return f"Duplicate hotkey '{hk}' ({values[hk]} and {label})"
            values[hk] = label
        return None

    def _on_save(self):
        error = self._validate_hotkeys()
        if error:
            QMessageBox.warning(self, "AIA", error)
            return

        c = self.config
        c.set("provider.api_key", self.api_key_edit.text().strip())
        c.set("provider.endpoint", self.endpoint_edit.text().strip())
        c.set("provider.model", self.model_combo.currentText().strip())
        c.set("general.replace_mode", self.replace_mode_combo.currentData())
        c.set("features.rewrite.language", self.rewrite_lang_combo.currentData())
        c.set("features.spellcheck.language", self.spellcheck_lang_combo.currentData())
        c.set("features.translate.target_language", self.target_lang_combo.currentData())
        c.set("features.ocr_translate.target_language", self.ocr_target_lang_combo.currentData())
        c.set("ocr.tesseract_path", self.tesseract_path_edit.text().strip())
        c.set("features.ocr_translate.ocr_languages", self.ocr_lang_edit.text().strip() or "eng")
        c.set("features.ocr_translate.confidence_threshold", self.conf_spin.value())

        for key, _ in HOTKEY_FEATURES:
            hk = self.hotkey_edits[key].text().strip().lower()
            c.set(f"features.{key}.hotkey", hk)
            c.set(f"features.{key}.enabled", bool(hk))

        autostart = self.autostart_check.isChecked()
        c.set("general.start_with_windows", autostart)
        win_utils.set_autostart(autostart)

        self.accept()

    def _on_test(self):
        # Temporarily save API fields so client picks them up
        self.config.set("provider.api_key", self.api_key_edit.text().strip())
        self.config.set("provider.endpoint", self.endpoint_edit.text().strip())
        self.config.set("provider.model", self.model_combo.currentText().strip())
        ok, msg = self.client.test_connection()
        if ok:
            QMessageBox.information(self, "AIA", msg)
        else:
            QMessageBox.warning(self, "AIA", msg)

    def _on_refresh_models(self):
        """Fetch the live list of free models from the provider."""
        self.config.set("provider.endpoint", self.endpoint_edit.text().strip())
        current = self.model_combo.currentText().strip()
        try:
            models = self.client.list_free_models()
        except Exception as e:
            QMessageBox.warning(self, "AIA", f"Could not fetch model list:\n{e}")
            return
        if not models:
            QMessageBox.warning(self, "AIA", "Provider returned no free models.")
            return
        self.model_combo.clear()
        self.model_combo.addItems(models)
        idx = self.model_combo.findText(current)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)
        else:
            self.model_combo.setCurrentIndex(0)
            if current:
                QMessageBox.information(
                    self, "AIA",
                    f"Model '{current}' is no longer available.\n"
                    f"Loaded {len(models)} free models - please pick a new one.",
                )
                return
        QMessageBox.information(self, "AIA", f"Loaded {len(models)} free models.")
