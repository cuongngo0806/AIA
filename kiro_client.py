"""AIA - AI API client (OpenAI-compatible chat completions, default: OpenRouter)."""
import logging
import time

import requests

log = logging.getLogger("aia.api")

SYSTEM_PROMPT = "You are a helpful translation and writing assistant. Always respond concisely with only the requested output."

# Language code -> full name (clearer instructions for the LLM).
LANG_NAMES = {
    "vi": "Vietnamese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "zh-CN": "Chinese (Simplified)",
    "fr": "French",
    "de": "German",
    "es": "Spanish",
}


def _lang_name(code):
    return LANG_NAMES.get(code, code)


PROMPTS = {
    "rewrite": (
        "Improve the grammar, clarity, and writing style of the following text. "
        "Keep the original language. Return ONLY the improved version without explanations:\n\n{text}"
    ),
    "rewrite_lang": (
        "Improve the grammar, clarity, and writing style of the following text. "
        "Write the result in {target_lang}. Return ONLY the improved version without explanations:\n\n{text}"
    ),
    "spellcheck": (
        "Check spelling and grammar in the following text. "
        "Return the corrected text ONLY. If there are no errors, return the text unchanged:\n\n{text}"
    ),
    "spellcheck_lang": (
        "Check spelling and grammar of the following {target_lang} text (treat it as {target_lang}). "
        "Return the corrected text ONLY. If there are no errors, return the text unchanged:\n\n{text}"
    ),
    "spellcheck_explain": (
        "Check spelling and grammar in the following text. Respond in this exact format:\n"
        "CORRECTED:\n<corrected text>\n"
        "ERRORS:\n<list each 'wrong → right' on its own line, or 'No errors found'>\n\n"
        "Text:\n{text}"
    ),
    "translate": (
        "Detect the language of the following text and translate it to {target_lang}. "
        "Return ONLY the translation:\n\n{text}"
    ),
    "ocr_translate": (
        "The following text was extracted from an image using OCR and may contain errors. "
        "First silently correct obvious OCR mistakes, then translate to {target_lang}. "
        "Return ONLY the translation:\n\n{text}"
    ),
}


class KiroApiError(Exception):
    pass


class KiroClient:
    def __init__(self, config):
        self.config = config

    def _call(self, prompt):
        api_key = self.config.api_key()
        endpoint = self.config.api_endpoint().rstrip("/")
        if not api_key:
            raise KiroApiError("API key not configured. Open Settings and set your API key.")

        url = f"{endpoint}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if "openrouter.ai" in endpoint:
            headers["HTTP-Referer"] = "https://github.com/aia-app"
            headers["X-Title"] = "AIA"
        payload = {
            "model": self.config.api_model(),
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.3,
            "max_tokens": 2000,
            # Some proxies (e.g. 9router) default to streaming — force off.
            "stream": False,
        }

        timeout = self.config.get("provider.timeout", 30)
        retries = self.config.get("provider.max_retries", 2)

        last_error = None
        for attempt in range(retries + 1):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                if resp.status_code == 429:
                    last_error = KiroApiError(
                        f"Rate limit reached ({self._error_detail(resp)}). "
                        "OpenRouter free models allow ~20 requests/min and "
                        "50 requests/day. Wait a minute or pick another "
                        ":free model in Settings."
                    )
                    time.sleep(2)
                    continue
                if resp.status_code == 404:
                    detail = self._error_detail(resp)
                    raise KiroApiError(
                        f"Model '{payload['model']}' not found on the provider ({detail}). "
                        "It may have been removed - open Settings, press Refresh next to "
                        "the model list, and pick another free model."
                    )
                if resp.status_code in (401, 403):
                    raise KiroApiError(
                        f"Authentication failed ({self._error_detail(resp)}). Check your API key in Settings."
                    )
                resp.raise_for_status()
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
            except KiroApiError:
                raise
            except requests.Timeout:
                last_error = KiroApiError("Request timed out.")
            except requests.RequestException as e:
                last_error = KiroApiError(f"Network/API error: {e}")
            except (KeyError, IndexError, ValueError) as e:
                last_error = KiroApiError(f"Unexpected API response: {e}")
        log.error("API call failed after %d attempts: %s", retries + 1, last_error)
        raise last_error

    @staticmethod
    def _error_detail(resp):
        """Extract a short error message from an error response body."""
        try:
            data = resp.json()
            msg = data.get("error", {}).get("message") or data.get("message")
            if msg:
                return str(msg)[:200]
        except ValueError:
            pass
        return f"HTTP {resp.status_code}"

    def list_free_models(self):
        """Fetch model IDs from the provider. Returns sorted list.

        On OpenRouter, only ':free' models are returned; for other
        providers (e.g. a local 9router proxy) all models are listed.
        """
        endpoint = self.config.api_endpoint().rstrip("/")
        resp = requests.get(f"{endpoint}/models", timeout=20)
        resp.raise_for_status()
        data = resp.json()
        ids = [m.get("id", "") for m in data.get("data", []) if m.get("id")]
        free = [i for i in ids if i.endswith(":free")]
        return sorted(free if free else ids)

    # --- Feature calls ----------------------------------------------------
    def rewrite(self, text, language="auto"):
        if language and language != "auto":
            return self._call(PROMPTS["rewrite_lang"].format(text=text, target_lang=_lang_name(language)))
        return self._call(PROMPTS["rewrite"].format(text=text))

    def spellcheck(self, text, explain=False, language="auto"):
        if explain:
            return self._call(PROMPTS["spellcheck_explain"].format(text=text))
        if language and language != "auto":
            return self._call(PROMPTS["spellcheck_lang"].format(text=text, target_lang=_lang_name(language)))
        return self._call(PROMPTS["spellcheck"].format(text=text))

    def translate(self, text, target_lang):
        return self._call(PROMPTS["translate"].format(text=text, target_lang=_lang_name(target_lang)))

    def ocr_translate(self, text, target_lang):
        return self._call(PROMPTS["ocr_translate"].format(text=text, target_lang=_lang_name(target_lang)))

    def test_connection(self):
        """Returns (ok, message)."""
        try:
            result = self._call("Reply with the single word: OK")
            return True, f"Connection OK (response: {result[:40]})"
        except KiroApiError as e:
            return False, str(e)
