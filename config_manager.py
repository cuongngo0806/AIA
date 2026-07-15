"""AIA - Config Manager: load/save user configuration."""
import json
import os
import shutil
import sys


def _app_dir():
    """Directory of the app (works for both script and PyInstaller exe)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = _app_dir()
DEFAULT_CONFIG_PATH = os.path.join(APP_DIR, "config.default.json")
USER_CONFIG_PATH = os.path.join(APP_DIR, "config.json")


class ConfigManager:
    def __init__(self):
        self._config = {}
        self.load()

    def load(self):
        if not os.path.exists(USER_CONFIG_PATH):
            if os.path.exists(DEFAULT_CONFIG_PATH):
                shutil.copyfile(DEFAULT_CONFIG_PATH, USER_CONFIG_PATH)
            else:
                raise FileNotFoundError(f"Missing {DEFAULT_CONFIG_PATH}")
        with open(USER_CONFIG_PATH, "r", encoding="utf-8") as f:
            self._config = json.load(f)

    def save(self):
        with open(USER_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(self._config, f, indent=2, ensure_ascii=False)

    # --- Generic access -------------------------------------------------
    def get(self, path, default=None):
        """Get value by dot path, e.g. 'general.replace_mode'."""
        node = self._config
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def set(self, path, value):
        keys = path.split(".")
        node = self._config
        for key in keys[:-1]:
            node = node.setdefault(key, {})
        node[keys[-1]] = value
        self.save()

    # --- Convenience ----------------------------------------------------
    @property
    def enabled(self):
        return self.get("general.enabled", True)

    def toggle_enabled(self):
        self.set("general.enabled", not self.enabled)
        return self.enabled

    def feature_enabled(self, name):
        return self.get(f"features.{name}.enabled", False)

    def feature_hotkey(self, name):
        return self.get(f"features.{name}.hotkey", "")

    def replace_mode(self):
        return self.get("general.replace_mode", "preview")

    def ignore_list(self):
        return [x.lower() for x in self.get("ignore_list", [])]

    def api_key(self):
        return self.get("provider.api_key", "")

    def api_endpoint(self):
        return self.get("provider.endpoint", "https://openrouter.ai/api/v1")

    def api_model(self):
        return self.get("provider.model", "meta-llama/llama-3.3-70b-instruct:free")
