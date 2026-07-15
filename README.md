# AIA — AI Assistant

Lightweight Windows tray app: rewrite, spell-check, translate và OCR-translate bằng AI (Kiro API, OpenAI-compatible).

## Hotkeys

| Phím | Chức năng |
|------|-----------|
| **F1** | Rewrite — cải thiện văn phong đoạn text đang bôi đen |
| **F3** | Spell check — kiểm tra chính tả |
| **F4** | Translate — tự nhận diện ngôn ngữ, dịch sang ngôn ngữ đích |
| **F5** | OCR Translate — kéo chọn vùng màn hình, đọc chữ trong ảnh và dịch |
| **F10** | Bật / tắt toàn bộ hotkey |

**Replace mode** (cấu hình trong Settings):
- `preview` — hiện popup, nhấn **Enter** để thay text, **Esc** để hủy
- `auto` — thay text ngay lập tức (F1/F3/F4)

## Cài đặt

```bat
cd AIA
pip install -r requirements.txt
python main.py
```

### OCR (F5) — cần Tesseract

1. Cài [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) (chọn thêm language pack `vie` nếu cần)
2. Kiểm tra path trong Settings (mặc định `C:\Program Files\Tesseract-OCR\tesseract.exe`)

### Cấu hình API

Chuột phải icon tray → **Settings** → nhập:
- **API key** — key Kiro của bạn
- **Endpoint** — ví dụ `https://api.kiro.ai/v1` (bất kỳ endpoint OpenAI-compatible nào đều dùng được: Groq, OpenRouter, Gemini-compat…)
- **Model** — tên model

Nhấn **Test Connection** để kiểm tra.

## Tính năng khác

- Chạy nền trong system tray, tự khởi động cùng Windows (registry `HKCU\...\Run`)
- Ignore list: không kích hoạt hotkey trong VS Code, terminal, cmd… (sửa trong `config.json`)
- Clipboard được backup/restore tự động khi capture text

## Build EXE

```bat
build.bat
REM → dist\AIA.exe
```

## Cấu trúc

```
AIA/
├── main.py               # Entry point + orchestration
├── config_manager.py     # Load/save config.json
├── kiro_client.py        # Kiro API client (OpenAI-compatible)
├── hotkey_manager.py     # Global hotkeys (keyboard lib → Qt signals)
├── text_capture.py       # Capture/replace text qua clipboard
├── ocr_engine.py         # mss screen capture + Tesseract OCR
├── win_utils.py          # Foreground process check, autostart registry
├── ui/
│   ├── system_tray.py    # Tray icon + menu
│   ├── popup_window.py   # Preview popup (Enter=apply, Esc=cancel)
│   ├── region_selector.py# Overlay chọn vùng màn hình (F5)
│   └── settings_window.py# Cửa sổ cài đặt
├── config.default.json   # Config mặc định
├── requirements.txt
└── build.bat             # PyInstaller build
```
