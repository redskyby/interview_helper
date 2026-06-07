# 🤖 AGENTS.md — Interview Helper AI Guide

## Project Overview
**Interview Helper** is a Windows desktop overlay that combines three external services:
1. **Audio recording** (sounddevice + numpy) → **Whisper transcription** (faster-whisper)
2. **LLM generation** (Ollama local server) → **Real-time UI display** (customtkinter)

All in a single file (~280 lines), event-driven with heavy threading to avoid UI freezing.

---

## 🏗️ Architecture Patterns

### Thread-Safe UI Updates (Critical)
**ALL UI updates must use `root.after(0, lambda: ...)`** — never update UI directly from threads.
- ✅ `self.root.after(0, lambda: self.status.configure(...))`  
- ❌ `self.status.configure(...)` in worker thread → **CRASH**

**Where this applies:** `_set_status()`, `_update_overlay()` methods — search for these when adding features.

### Event Flow Pipeline
```
Hotkey Press (keyboard) 
  → _start_recording() [thread]
  → Audio callback writes frames
  → Hotkey Release 
  → _transcribe_and_answer() [thread]
  → _get_ai_answer() [LLM call, blocking]
  → _update_overlay() [thread-safe UI update]
```

### External Service Dependencies
- **Ollama server** must be running (`ollama serve`). If not: `_get_ai_answer()` catches exception and shows error.
- **Whisper model** loads async in `_load_whisper()` at startup. If slow/missing: `_transcribe_and_answer()` checks `self.whisper_model is None` and retries.
- Both services required for full functionality; each has graceful degradation.

---

## 🔄 Key Code Patterns

### Hotkey Detection (Push-to-Talk)
```python
keyboard.on_press_key("r", self._on_r_press, suppress=False)
keyboard.on_release_key("r", self._on_r_release, suppress=False)
# Only activates if Ctrl+Alt held (checked in _ctrl_alt_held())
```
**Pattern:** Single hotkey with modifier state check, not `keyboard.add_hotkey()` for recording (that's only for Ctrl+Alt+S).

### CV Personalization (Human-Critical)
The `_get_ai_answer()` method has a hardcoded prompt with candidate CV facts:
```python
prompt = f"""You are a real-time interview assistant...
Pavel Dotcenko — Frontend Developer, 33, Minsk:
- Stack: React, TypeScript, ...
...
Interviewer: {question}
Pavel:"""
```
**When modifying:** Keep the STRICT RULES block intact (rule violations break the UX). Facts must be accurate; LLM uses them verbatim in first-person answers.

### Status Label + Text Display
- `self.status` = one-liner indicating state (🔴 Recording, ⏳ Transcribing, 💬 Generating, ✅ Ready)
- `self.textbox` = main display (question + answer in `❓ Question:\n...\n\n✅ Answer:...` format)

---

## 🛠️ Development Workflows

### Running Locally
1. Terminal 1: `ollama serve` (must stay running)
2. Terminal 2: `python interview_helper.py`
3. Use hotkeys: `Ctrl+Alt+R` (hold & speak), `Ctrl+Alt+S` (clipboard), `Esc` (quit)

### Testing Changes
- **UI changes**: Edit `_build_ui()` or status colors
- **Prompt tuning**: Modify the prompt string in `_get_ai_answer()` and test with `Ctrl+Alt+S`
- **Hotkey changes**: Modify constants at top (`HOTKEY_RECORD`, `HOTKEY_ASK`) or keyboard handlers
- **Audio settings**: Adjust `SAMPLE_RATE`, `WHISPER_MODEL` at top of file

### Common Issues & Fixes
| Symptom | Cause | Fix |
|---|---|---|
| Hotkeys don't work | Not running as Administrator | Re-run PowerShell as admin |
| Whisper stuck loading | Model downloading in background | Check `self.whisper_model is None` → wait or pull manually |
| Ollama error in answer | Server not running | Start `ollama serve` in separate terminal |
| UI freezes | Direct UI call from thread | Use `root.after()` wrapper |

---

## 📝 Code Organization

### File Structure
- **Lines 1–21**: Imports + config constants (`LLM_MODEL`, `HOTKEY_*`, `SAMPLE_RATE`)
- **Lines 23–30**: Window init + geometry
- **Lines 60–86**: `_build_ui()` + drag handlers
- **Lines 90–103**: Async Whisper loader
- **Lines 108–147**: Hotkey + recording logic
- **Lines 152–195**: Transcription → LLM → display pipeline
- **Lines 217–246**: LLM prompt + Ollama call
- **Lines 251–270**: Thread-safe UI utilities + clipboard helper

### Method Naming Convention
All helper methods prefixed with `_` (private). Public: only `__init__()` and indirect via hotkey callbacks.

### Language
Comments and status messages are in Russian (user's native language). Keep this when adding features.

---

## 🚀 Common Modifications

### Change LLM Model
```python
LLM_MODEL = "mistral:7b"  # Line 12 → reload Ollama with: ollama pull mistral:7b
```

### Adjust Whisper Quality
```python
WHISPER_MODEL = "base"  # Line 13 → faster but less accurate | smaller VRAM
```

### Customize Hotkeys
```python
HOTKEY_RECORD = "ctrl+shift+r"  # Line 15
HOTKEY_ASK = "ctrl+shift+s"     # Line 16
```

### Add New Input Method
Follow the pattern in `_ask_from_clipboard()`:
1. Get input (clipboard, file, etc.)
2. Validate (min length check, etc.)
3. Thread → `_get_ai_answer()` → `_update_overlay()`
4. Update status label

---

## 🔐 Constraints

- **Single-threaded UI**: customtkinter not thread-safe; all updates via `root.after()`
- **No persistence**: Answers not saved between sessions
- **Local-only**: Requires Ollama + Whisper to run; no cloud fallback
- **Windows-focused**: Hotkey library is Windows primary; may require tweaks on macOS/Linux
- **Always-on-top**: By design (`root.attributes("-topmost", True)`) — can't be minimized below other windows

---

## 📚 Key Files to Know
- `interview_helper.py` — The entire application (this is it)
- `README.md` — Setup + hardware requirements
- Dependencies: `requirements.txt` not included; install manually per README


