"""AIA - OCR engine: screen capture + Tesseract OCR with preprocessing."""
import logging
import os

log = logging.getLogger("aia.ocr")


def capture_region(x, y, width, height):
    """Capture a screen region, return PIL Image."""
    import mss
    from PIL import Image

    with mss.mss() as sct:
        monitor = {"left": x, "top": y, "width": width, "height": height}
        shot = sct.grab(monitor)
        return Image.frombytes("RGB", shot.size, shot.rgb)


def _preprocess(img):
    """Preprocess PIL image for better OCR. Falls back to original if cv2 missing."""
    try:
        import cv2
        import numpy as np

        arr = np.array(img)
        gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)

        # Upscale small captures for better OCR accuracy
        h, w = gray.shape
        if h < 300:
            scale = max(2, 300 // max(h, 1))
            gray = cv2.resize(gray, (w * scale, h * scale), interpolation=cv2.INTER_CUBIC)

        # CLAHE contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)

        # Denoise + Otsu threshold
        gray = cv2.fastNlMeansDenoising(gray, h=10)
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        from PIL import Image
        return Image.fromarray(thresh)
    except ImportError:
        log.debug("cv2 not available, using raw image")
        return img
    except Exception as e:
        log.warning("Preprocess failed (%s), using raw image", e)
        return img


class OCREngine:
    def __init__(self, config):
        self.config = config
        self._configure_tesseract()

    def _configure_tesseract(self):
        import pytesseract
        path = self.config.get("ocr.tesseract_path", "")
        if path and os.path.exists(path):
            pytesseract.pytesseract.tesseract_cmd = path

    def is_available(self):
        try:
            import pytesseract
            pytesseract.get_tesseract_version()
            return True
        except Exception:
            return False

    def recognize(self, img):
        """OCR a PIL image. Returns (text, avg_confidence)."""
        import pytesseract

        if self.config.get("ocr.preprocessing", True):
            img = _preprocess(img)

        lang = self.config.get("features.ocr_translate.ocr_languages", "eng")
        try:
            data = pytesseract.image_to_data(
                img, lang=lang, output_type=pytesseract.Output.DICT
            )
        except pytesseract.TesseractError as e:
            log.error("Tesseract error: %s", e)
            # Retry with default English only (lang pack may be missing)
            data = pytesseract.image_to_data(
                img, lang="eng", output_type=pytesseract.Output.DICT
            )

        words = []
        confidences = []
        for txt, conf in zip(data["text"], data["conf"]):
            txt = txt.strip()
            if not txt:
                continue
            try:
                conf = float(conf)
            except (TypeError, ValueError):
                conf = -1
            if conf >= 0:
                words.append(txt)
                confidences.append(conf)

        text = " ".join(words)
        avg_conf = sum(confidences) / len(confidences) if confidences else 0.0
        return text, avg_conf

    def capture_and_recognize(self, x, y, width, height):
        """Capture region and OCR it. Returns (text, confidence)."""
        img = capture_region(x, y, width, height)
        return self.recognize(img)
