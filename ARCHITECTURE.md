# INTERVIEWACE — System Architecture

## 1. High-Level Overview

INTERVIEWACE is a Python + Streamlit application backed by SQLite for persistent user and interview state, Google Gemini (`google-genai`) for validated question generation and technical answer evaluation, `gTTS` + `SpeechRecognition` + `PyAV` for voice interaction, OpenCV + `streamlit-webrtc` for opt-in camera observations, and `PyMuPDF` for resume parsing and PDF report generation.

```text
+-------------------------------------------------------------------+
|                        Streamlit Frontend                         |
|  frontend/app.py -> styles.py + state.py + frontend/pages/*       |
|  (14 pages: Public Auth, Practice/Voice/Video, Results/Analytics) |
+---------------------------------+---------------------------------+
                                  |
         +------------------------+------------------------+
         |                        |                        |
         v                        v                        v
+-----------------+     +------------------+     +------------------+
| Auth & Database |     | AI & Questions   |     | Media & Reports  |
| - auth.py       |     | - ai_evaluator.py|     | - speech.py      |
| - database.py   |     | - questions.py   |     | - voice_interv.. |
| (SQLite)        |     | - resume_parser  |     | - comm_analytics |
+-----------------+     +------------------+     | - video_observer |
                                                 | - pdf_report.py  |
                                                 +------------------+
```

## 2. Backend Modules

- **`backend/config.py`**: Loads `.env` via `python-dotenv`, reads `GEMINI_API_KEY` and `GEMINI_MODEL`, and provides `is_gemini_configured()` / `validate_gemini_config()` without crashing module imports or exposing secrets.
- **`backend/database.py`**: SQLite persistence layer at `data/interviewace.db`, with foreign keys, table initialization, and user-scoped session history, details, analytics, and deletion. Tests use temporary databases.
- **`backend/auth.py`**: PBKDF2-HMAC-SHA256 password hashing, constant-time verification, database-backed session token lifecycle, expiry and logout revocation. Public password recovery is disabled until a verified delivery channel exists.
- **`backend/questions.py`**: Curated `QUESTION_BANK` (4 roles × 3 levels × 10 questions = 120 questions), backward-compatible difficulty aliases, and `get_interview_questions()`. Gemini is the primary source when configured; invalid or unavailable generation explicitly falls back to the curated bank.
- **`backend/ai_evaluator.py`**: Lazy-initialized `google.genai.Client` providing structured answer evaluation (`score`, `rating`, `verdict`, `strengths`, `weaknesses`, `improvements`, `feedback`, `sample_answer`, `coach_message`), validated role-specific question generation, contextual follow-up questions, and overall session summaries.
- **`backend/resume_parser.py`**: Extracts plain text from uploaded `.pdf` and `.txt` files using `pymupdf` (`MAX_CONTEXT_CHARS = 4000`).
- **`backend/speech.py` & `backend/voice_interviewer.py`**: Real microphone audio duration calculation and WebM/Opus/Ogg-to-16kHz-mono-PCM-WAV conversion via PyAV (`av`), Google Speech Recognition transcription, and `gTTS` MP3 generation.
- **`backend/communication_analytics.py`**: Computes `word_count`, `sentence_count`, `duration_seconds`, `words_per_minute` (only when audio duration > 0), `filler_count`, `repeated_words_count`, `long_pauses_count` (only when pause timings are provided), `completeness_score`, `vocabulary_diversity`, `communication_score`, strengths, improvements, and speaking suggestions.
- **`backend/video_observer.py`**: Thread-safe OpenCV callback used by `streamlit-webrtc`. With user consent, webcam frames are streamed to the app server for face visibility, approximate framing, lighting, and rough camera-facing observations. The app persists aggregate observations with interview results, not raw frame contents; it does not identify people or infer emotion, personality, intelligence, or honesty.
- **`backend/pdf_report.py`**: Generates multi-page A4 PDF interview reports via `pymupdf.Story` and `pymupdf.DocumentWriter`.
- **`backend/main.py`**: Preserved CLI interview runner.

## 3. Frontend Architecture

- **`frontend/app.py`**: Router, sidebar navigation, theme switcher, and `sys.path` setup.
- **`frontend/styles.py`**: Light and Dark mode CSS variables and responsive component styling.
- **`frontend/state.py`**: Centralized Streamlit session state and unified interview lifecycle (`start_interview_session`, `submit_and_evaluate_answer`, `finalize_interview_session`). Authentication tokens remain in server-side session state; legacy URL tokens are removed and never used to restore login.
- **`frontend/pages/`**:
  - `public_pages.py`: Landing, Login, Register, Forgot Password.
  - `dashboard_pages.py`: Dashboard, User Profile, Settings.
  - `interview_pages.py`: Daily Practice, Mock Interview, Voice Interview, Video Interview.
  - `analytics_pages.py`: Interview Results, Interview History, Performance Analytics.
