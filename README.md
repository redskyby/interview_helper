# 🎙️ Interview Helper — Real-Time AI Assistant

> A desktop overlay that listens to your interviewer via microphone, transcribes the question using Whisper, and instantly generates a confident, personalized answer using a local LLM — all without leaving your screen.

---

## 📌 What It Does

- **Push-to-talk recording** — hold `Ctrl+Alt+R` while the interviewer speaks, release to transcribe
- **Speech-to-text** via [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (offline, no internet needed)
- **AI-generated answers** via [Ollama](https://ollama.com) running locally on your machine
- **Always-on-top overlay** — sits in the corner of your screen, invisible to screen share tools
- **CV-aware responses** — answers are personalized based on your background
- **Clipboard fallback** — paste a question manually with `Ctrl+Alt+S`

---

## 💻 Hardware & Software Used (Author's Setup)

| Component | Spec |
|---|---|
| CPU | Intel Core i5-12400F |
| RAM | 16 GB |
| GPU | **NVIDIA GeForce RTX 3060 12 GB** |
| OS | Windows 11 64-bit |
| LLM | `qwen2.5:14b` via Ollama |
| Whisper | `faster-whisper small` on CUDA (float16) |

> The RTX 3060 12 GB VRAM is key — it fits `qwen2.5:14b` fully on GPU for fast inference (~4–6 sec per answer).

---

## ⚙️ LLM Alternatives by Hardware

### 🟢 Low-end (4–8 GB VRAM or CPU only)

| Hardware Example | Recommended Model | Command |
|---|---|---|
| GTX 1060 6GB / CPU only | `qwen2.5:7b` | `ollama pull qwen2.5:7b` |
| RTX 2060 8GB | `llama3.1:8b` | `ollama pull llama3.1:8b` |
| 8 GB RAM, no GPU | `phi3:mini` | `ollama pull phi3:mini` |

> On CPU-only machines, use `device="cpu"` and `compute_type="int8"` in the script settings.

### 🔵 Mid-range (10–12 GB VRAM) — Author's setup

| Hardware Example | Recommended Model | Command |
|---|---|---|
| RTX 3060 12GB | `qwen2.5:14b` ✅ | `ollama pull qwen2.5:14b` |
| RTX 3080 10GB | `qwen2.5:14b` | `ollama pull qwen2.5:14b` |
| RX 6700 XT 12GB | `mistral:7b` | `ollama pull mistral:7b` |

### 🔴 High-end (16–24 GB VRAM)

| Hardware Example | Recommended Model | Command |
|---|---|---|
| RTX 3090 / 4090 24GB | `qwen2.5:32b` | `ollama pull qwen2.5:32b` |
| RTX 4080 16GB | `mixtral:8x7b` | `ollama pull mixtral:8x7b` |
| A100 40GB | `llama3.1:70b` | `ollama pull llama3.1:70b` |

---

## 🚀 Installation & Setup

### 1. Install Ollama

Open **PowerShell** and run:

```powershell
irm https://ollama.com/install.ps1 | iex
```

After installation, start the Ollama server:

```powershell
ollama serve
```

> Keep this terminal open while using the app.

---

### 2. Download Your LLM Model

Choose a model based on your hardware (see table above). For the author's setup:

```powershell
ollama pull qwen2.5:14b
```

Verify it's available:

```powershell
ollama list
```

---

### 3. Install Python

Download Python **3.10 or newer** from the official site:

👉 https://www.python.org/downloads/

> ⚠️ During installation, check **"Add Python to PATH"** — this is required.

Verify installation:

```powershell
python --version
```

---

### 4. Install Dependencies

```powershell
pip install faster-whisper sounddevice numpy customtkinter ollama keyboard
```

If you have an NVIDIA GPU, also install CUDA libraries for faster Whisper:

```powershell
pip install nvidia-cublas-cu12 nvidia-cudnn-cu12
```

> **Windows tip:** If you get symlink warnings from HuggingFace, enable Developer Mode:
> `Settings → Privacy & Security → For Developers → Developer Mode → On`
> Then restart PowerShell.

---

### 5. Customize the Prompt (Your CV / Personal Context)

Open `interview_helper.py` and find the `_get_ai_answer` method (~line 210).

You'll see a block like this:

```python
prompt = f"""You are a real-time interview assistant. Output ONLY the answer Pavel should say out loud.

Pavel Dotcenko — Frontend Developer, 33, Minsk:
- Stack: React, TypeScript, JavaScript ES6+, ...
- Last role: Software Engineer at MZKT ...
...
"""
```

**Replace the candidate info with your own:**

```python
prompt = f"""You are a real-time interview assistant. Output ONLY the answer [YOUR NAME] should say out loud.

[YOUR NAME] — [YOUR ROLE], [YOUR AGE], [YOUR CITY]:
- Stack: [YOUR TECH STACK]
- Last role: [COMPANY] ([DATES]): [WHAT YOU DID]
- Education: [YOUR UNIVERSITY / COURSES]
- Languages: [YOUR LANGUAGES]
- Hobbies: [OPTIONAL]

STRICT RULES:
1. Write ONLY what the candidate says. No preamble, no "Sure", no meta-commentary.
2. First person: "I built...", "I worked on..."
3. Answer in the SAME language as the question.
4. Max 5 sentences. Natural spoken tone.

Interviewer: {{question}}
[YOUR NAME]:"""
```

> The more specific your background info, the more natural and accurate the answers will be.

---

### 6. Configure Model Settings

At the top of `interview_helper.py`, adjust these variables:

```python
LLM_MODEL     = "qwen2.5:14b"   # change to your chosen model
WHISPER_MODEL = "small"          # tiny / base / small / medium
```

For **CPU-only** machines, also change inside `_load_whisper()`:

```python
device="cpu",
compute_type="int8",
```

---

### 7. Run the App

Make sure `ollama serve` is running, then:

```powershell
python interview_helper.py
```

The overlay will appear in the **top-right corner** of your screen.

---

## ⌨️ Hotkeys

| Hotkey | Action |
|---|---|
| `Ctrl+Alt+R` (hold) | Record microphone — release to transcribe & answer |
| `Ctrl+Alt+S` | Answer using text copied to clipboard |
| `Esc` | Close the app |

> You can drag the overlay window anywhere on screen by clicking and dragging.

---

## 🗂️ Project Structure

```
interview_helper.py   # main application
README.md             # this file
```

---

## 📦 Dependencies

| Package | Purpose |
|---|---|
| `faster-whisper` | Offline speech-to-text (Whisper model) |
| `sounddevice` | Microphone input |
| `numpy` | Audio buffer processing |
| `customtkinter` | Modern dark UI overlay |
| `ollama` | Python client for local LLM |
| `keyboard` | Global hotkey detection |

---

## ⚠️ Notes

- **ollama serve must be running** before launching the script
- On first launch, Whisper downloads the model (~150–500 MB depending on size)
- The overlay is always-on-top but does **not** capture screen — safe for video calls
- On Windows, run as **Administrator** if hotkeys don't respond
