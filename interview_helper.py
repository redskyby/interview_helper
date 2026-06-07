import customtkinter as ctk
import ollama
import keyboard
import threading
import numpy as np
import sounddevice as sd
import tempfile
import os
import wave
import gc

# ─── Настройки ───────────────────────────────────────────────
LLM_MODEL = "qwen2.5:14b"
WHISPER_MODEL = "small"         # tiny / base / small / medium
SAMPLE_RATE = 16000             # Whisper ожидает 16kHz
HOTKEY_RECORD = "ctrl+alt+r"   # удерживай пока говоришь
HOTKEY_ASK    = "ctrl+alt+s"   # ответить на текст из буфера
# ─────────────────────────────────────────────────────────────

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class InterviewHelper:
    def __init__(self):
        self.root = ctk.CTk()
        self.root.title("Interview Helper")
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.93)
        self.root.overrideredirect(True)

        screen_w = self.root.winfo_screenwidth()
        self.root.geometry(f"540x520+{screen_w - 570}+60")

        # ── Whisper загружается один раз при старте ──
        self.whisper_model = None
        self._load_whisper()

        # ── Буфер записи ──
        self._audio_frames: list[np.ndarray] = []
        self._recording = False
        self._record_stream = None

        # ── UI ──
        self._build_ui()

        # ── Горячие клавиши ──
        # Push-to-talk: нажать и держать Ctrl+Alt+R
        keyboard.on_press_key("r", self._on_r_press,   suppress=False)
        keyboard.on_release_key("r", self._on_r_release, suppress=False)

        # Вставить вопрос из буфера обмена
        keyboard.add_hotkey(HOTKEY_ASK, self._ask_from_clipboard)

        self.root.bind("<Escape>", lambda e: self.root.quit())
        self.root.mainloop()

    # ─────────────────────────────────────────────────────────
    #  UI
    # ─────────────────────────────────────────────────────────
    def _build_ui(self):
        self.textbox = ctk.CTkTextbox(
            self.root, width=515, height=400, font=("Segoe UI", 14), wrap="word"
        )
        self.textbox.pack(padx=12, pady=(12, 4))

        self.status = ctk.CTkLabel(
            self.root,
            text="Готов  |  Ctrl+Alt+R — держи и говори  |  Esc — выход",
            font=("Segoe UI", 12),
            text_color="lightgreen",
        )
        self.status.pack(pady=6)

        # Маленький drag-handle чтобы двигать окно
        self.root.bind("<ButtonPress-1>",   self._drag_start)
        self.root.bind("<B1-Motion>",        self._drag_move)

    def _drag_start(self, e):
        self._drag_x = e.x
        self._drag_y = e.y

    def _drag_move(self, e):
        x = self.root.winfo_x() + e.x - self._drag_x
        y = self.root.winfo_y() + e.y - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    # ─────────────────────────────────────────────────────────
    #  Загрузка Whisper
    # ─────────────────────────────────────────────────────────
    def _load_whisper(self):
        def load():
            try:
                from faster_whisper import WhisperModel
                self.whisper_model = WhisperModel(
                    WHISPER_MODEL,
                    device="cpu",
                    compute_type="int8",
                )
            except Exception as e:
                self.whisper_model = None
                print(f"[Whisper] Не удалось загрузить: {e}")

        threading.Thread(target=load, daemon=True).start()

    # ─────────────────────────────────────────────────────────
    #  Push-to-talk: только когда зажат Ctrl+Alt
    # ─────────────────────────────────────────────────────────
    def _ctrl_alt_held(self) -> bool:
        return keyboard.is_pressed("ctrl") and keyboard.is_pressed("alt")

    def _on_r_press(self, _event):
        if self._ctrl_alt_held() and not self._recording:
            self._start_recording()

    def _on_r_release(self, _event):
        if self._recording:
            self._stop_recording()

    # ─────────────────────────────────────────────────────────
    #  Запись
    # ─────────────────────────────────────────────────────────
    def _start_recording(self):
        self._recording = True
        self._audio_frames = []
        self._set_status("🔴 Запись...  отпусти R когда закончишь", "red")

        def callback(indata, frames, time_info, status):
            if self._recording:
                self._audio_frames.append(indata.copy())

        self._record_stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            callback=callback,
        )
        self._record_stream.start()

    def _stop_recording(self):
        self._recording = False
        if self._record_stream:
            self._record_stream.stop()
            self._record_stream.close()
            self._record_stream = None

        self._set_status("⏳ Распознаю речь...", "yellow")
        threading.Thread(target=self._transcribe_and_answer, daemon=True).start()

    # ─────────────────────────────────────────────────────────
    #  Транскрипция + ответ
    # ─────────────────────────────────────────────────────────
    def _transcribe_and_answer(self):
        if not self._audio_frames:
            self._set_status("Ничего не записано", "orange")
            return

        if self.whisper_model is None:
            self._set_status("Whisper ещё грузится — подожди...", "orange")
            return

        # Собираем numpy-массив → сохраняем во временный WAV
        audio = np.concatenate(self._audio_frames, axis=0).flatten()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            with wave.open(tmp_path, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)          # 16-bit
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes((audio * 32767).astype(np.int16).tobytes())

            segments, _ = self.whisper_model.transcribe(
                tmp_path,
                language=None,             # авто-определение языка
                beam_size=5,
            )
            question = " ".join(seg.text for seg in segments).strip()
            segments = None  # Освобождаем память
        except Exception as e:
            self._set_status(f"Ошибка транскрипции: {e}", "red")
            return
        finally:
            os.unlink(tmp_path)
            # Очистка контейнера аудио-фреймов
            self._audio_frames = []
            # Явная очистка памяти
            del audio
            gc.collect()

        if not question:
            self._set_status("Речь не распознана — попробуй снова", "orange")
            return

        self._set_status("💬 Генерирую ответ...", "orange")
        answer = self._get_ai_answer(question)
        self._update_overlay(f"❓ Вопрос:\n{question}\n\n✅ Ответ:\n{answer}")
        self._set_status(
            "Готов  |  Ctrl+Alt+R — говори  |  Ctrl+Alt+S — из буфера", "lightgreen"
        )

    # ─────────────────────────────────────────────────────────
    #  Буфер обмена
    # ─────────────────────────────────────────────────────────
    def _ask_from_clipboard(self):
        question = self._get_clipboard()
        if not question or len(question) < 5:
            self._set_status("Буфер пуст — скопируй вопрос и повтори", "orange")
            return
        self._set_status("💬 Генерирую ответ...", "orange")
        threading.Thread(target=self._answer_question, args=(question,), daemon=True).start()

    def _answer_question(self, question: str):
        answer = self._get_ai_answer(question)
        self._update_overlay(f"❓ Вопрос:\n{question}\n\n✅ Ответ:\n{answer}")
        self._set_status(
            "Готов  |  Ctrl+Alt+R — говори  |  Ctrl+Alt+S — из буфера", "lightgreen"
        )
        gc.collect()  # Очистка памяти после обработки

    # ─────────────────────────────────────────────────────────
    #  Ollama
    # ─────────────────────────────────────────────────────────
    def _get_ai_answer(self, question: str) -> str:
        prompt = f"""You are a real-time interview assistant. Output ONLY the answer Pavel should say out loud — nothing else.

Pavel Dotcenko — Frontend Developer, 33, Minsk:
- Stack: React, TypeScript, JavaScript ES6+, Next.js, Redux Toolkit, REST API, Axios, JWT, MySQL, Docker, Git
- Last role: Software Engineer at MZKT (Nov 2024 – Feb 2026): built spare parts ERP module in React+TS+Redux for 100+ employees, Axios+JWT integration, Docker Compose, MySQL analytics queries, Excel JS automation
- Freelance: React+TS app, JWT auth, Redux, REST API, deployed to production
- Education: Polotsk State University — Software Engineering (2025); Node.js course at LeverX (2025)
- English B1, Russian C2
- Hobbies: if asked, mention something realistic like open-source side projects or gaming

STRICT RULES — violations are not allowed:
1. Write ONLY what Pavel says. No preamble, no "Sure", no "Here is an answer", no meta-commentary.
2. First person: "I built...", "I worked on...", "My experience is..."
3. Answer in the SAME language as the question.
4. Max 5 sentences. Natural spoken English/Russian, not formal writing.
5. For "tell me about yourself" — a punchy 4-sentence pitch: who, stack, recent project, motivation.
6. Reference CV facts only when relevant. Don't list skills robotically.

Interviewer: {question}
Pavel:"""
        try:
            resp = ollama.chat(
                model=LLM_MODEL,
                messages=[{"role": "user", "content": prompt}],
                options={"temperature": 0.7},
            )
            return resp["message"]["content"]
        except Exception as e:
            return f"Ошибка Ollama. Убедись что `ollama serve` запущен.\n\n{e}"

    # ─────────────────────────────────────────────────────────
    #  Утилиты UI (thread-safe через after)
    # ─────────────────────────────────────────────────────────
    def _set_status(self, text: str, color: str):
        self.root.after(0, lambda: self.status.configure(text=text, text_color=color))

    def _update_overlay(self, text: str):
        def _do():
            self.textbox.delete("1.0", "end")
            self.textbox.insert("1.0", text)
        self.root.after(0, _do)

    @staticmethod
    def _get_clipboard() -> str:
        try:
            import tkinter as tk
            r = tk.Tk()
            r.withdraw()
            t = r.clipboard_get()
            r.destroy()
            return t.strip()
        except Exception:
            return ""


# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Interview Helper запущен")
    print(f"  Ctrl+Alt+R  — push-to-talk (держи пока говоришь)")
    print(f"  Ctrl+Alt+S  — ответить на текст из буфера обмена")
    print(f"  Esc         — выход")
    InterviewHelper()
