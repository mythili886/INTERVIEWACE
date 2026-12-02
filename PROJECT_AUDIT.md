# INTERVIEWACE — Project Audit & Integration Plan

**Branch:** `complete-interviewace`  
**Audit Date:** 2026-12-02  
**Status:** Phase 1 & Phase 2 Complete — Awaiting User Approval Before Implementation

---

## 1. Executive Summary

INTERVIEWACE is an existing collaborative Python + Streamlit AI mock interview preparation platform. Inspection of the repository shows active parallel contributions across branches:

- **`complete-interviewace` (current branch):** Contains the Streamlit UI (`frontend/app.py`), Gemini AI answer evaluator (`backend/ai_evaluator.py`), static question bank (`backend/questions.py`), speech transcription & basic speech metrics (`backend/speech.py`), TTS/STT helper (`backend/voice_interviewer.py`), CLI runner (`backend/main.py`), and environment config (`backend/config.py`).
- **`origin/feature/navya-database` (remote collaborative branch):** Contains an unmerged SQLite persistence layer (`backend/database.py`) and database unit tests (`tests/test_database.py`).

While the core Gemini evaluation, gTTS voice output, `streamlit-mic-recorder` input, and `streamlit-webrtc` + OpenCV Haar Cascade webcam observation prototype exist, the platform currently lacks user authentication, database integration on the active branch, dedicated pages (Landing, Auth, Voice/Video Interview, Results, History, Analytics, Profile, Settings), dark/light theme switching, dynamic/resume/JD-based question generation, complete communication analytics, PDF report export, and automated test coverage on `complete-interviewace`.

---

## 2. Repository & Environment Inventory

### 2.1 Git Branch State
- **Checked-out branch:** `complete-interviewace` (working tree clean)
- **Other branches:** `main`, `remotes/origin/main`, `remotes/origin/feature/navya-database`
- **Recent commits on `complete-interviewace`:**
  - `770d8cb` — Add AI voice interview features
  - `babe04c` — Add Streamlit frontend and update Gemini evaluator
  - `564bb4a` — Merge remote main
  - `20fdb7b` — Merge remote repository
  - `722feb0` — Add InterviewAce backend

### 2.2 Existing Files on `complete-interviewace`

| File | Size | Role | Status |
|---|---|---|---|
| `backend/__init__.py` | 0 B | Package marker | Complete |
| `backend/config.py` | 311 B | Loads `.env`, `GEMINI_API_KEY`, `GEMINI_MODEL` | Working, rigid import-time raise |
| `backend/questions.py` | 5,233 B | Static `QUESTION_BANK` & `MOCK_INTERVIEW_QUESTIONS` | Working, static only (5 Qs/difficulty) |
| `backend/ai_evaluator.py` | 2,715 B | `evaluate_answer(question, answer, role)` via `google-genai` | Working core, needs `weaknesses` & dynamic Qs |
| `backend/speech.py` | 3,383 B | `get_audio_duration`, `transcribe_audio`, `analyze_speech` | Partial; WAV-only assumption & basic metrics |
| `backend/voice_interviewer.py` | 1,559 B | `generate_question_audio`, `transcribe_audio` | Unused by frontend; duplicates `speech.py` |
| `backend/main.py` | 2,641 B | CLI interview runner (`start_interview`) | Working CLI |
| `frontend/app.py` | 37,116 B | 1,532-line Streamlit UI (4 views + video dialog) | Monolithic prototype |
| `requirements.txt` | 198 B | Python dependencies | Present |
| `README.md` | 56 B | 2-line placeholder | Incomplete |
| `.gitignore` | 4,959 B | Python/env ignores (excludes `.env`, `.venv`) | Present |

### 2.3 Unmerged Files on `origin/feature/navya-database`
- `backend/database.py`: SQLite schema (`interview_sessions`, `interview_answers`) using `DATA_DIR / "interviewace.db"`, context-managed connections with foreign keys, CRUD helpers (`initialize_database`, `create_interview_session`, `save_interview_answer`, `save_evaluation`, `complete_interview_session`, `get_interview_history`, `get_interview_details`).
- `tests/test_database.py`: 8 `unittest` test cases using isolated temporary SQLite databases.

### 2.4 Runtime Environment (`.venv-1`)
- **Python:** `3.14.2`
- **Key Installed Libraries:** `streamlit==1.68.0`, `google-genai==3.6.1`, `streamlit-webrtc==0.79.1`, `streamlit-mic-recorder==0.0.8`, `gTTS==2.5.4`, `SpeechRecognition==3.18.0`, `opencv-python-headless==5.1.0.95`, `av==19.0.2`, `pymupdf==2.2`, `numpy==2.5.5`, `pandas==3.1.2`, `pillow==13.0.0`, `cryptography==51.0.0`, `python-dotenv==1.2.4`.

---

## 3. Detailed Gap, Bug & Architecture Audit

### 3.1 Configuration & Gemini Integration (`backend/config.py`, `backend/ai_evaluator.py`)
- **Import-time exception:** `backend/config.py` raises `ValueError` at import time if `GEMINI_API_KEY` is missing, preventing module imports during offline unit tests or showing an unformatted crash in Streamlit instead of a friendly UI warning.
- **Default model fallback:** `GEMINI_MODEL` defaults to `"gemini-3.5-flash-lite"` if unset in `.env`. Should remain configurable via `.env` and gracefully surface API/model errors without ever returning fake `"SAFE"` or full-mark responses.
- **Incomplete evaluation schema:** `evaluate_answer()` returns `score`, `rating`, `verdict`, `strengths`, `improvements`, `feedback`, `sample_answer`, `coach_message`, but omits `weaknesses` (explicitly requested in Section 5).
- **Missing AI features:** No AI question generation for dynamic role/difficulty questions (5–10 questions), follow-up questions, resume-based questions (note `PyMuPDF` is already in `requirements.txt` for PDF resume parsing!), or job-description-based questions.

### 3.2 Question Bank (`backend/questions.py`)
- Currently supports the 4 required roles (`Python Developer`, `Java Developer`, `Web Developer`, `Data Analyst`) with `Easy`, `Medium`, `Hard` levels (5 static questions each).
- **Bug in `frontend/app.py`:** Daily Practice allows selecting `5`, `10`, or `15` questions, but `QUESTION_BANK[role][difficulty]` only has 5 questions, so selecting `10` or `15` silently caps at 5.
- **Difficulty naming:** Prompt specifies `Beginner`, `Intermediate`, and `Advanced` (while preserving backward compatibility with `Easy`/`Medium`/`Hard` for existing callers like `backend/main.py`).

### 3.3 Voice & Speech Modules (`backend/speech.py`, `backend/voice_interviewer.py`)
- **Code duplication:**
  - `transcribe_audio()` is defined in both `backend/speech.py` and `backend/voice_interviewer.py`.
  - `gTTS` audio synthesis exists in both `backend/voice_interviewer.py` (`generate_question_audio`) and `frontend/app.py` (`generate_speech`). `frontend/app.py` does not use `backend/voice_interviewer.py`.
- **Audio format compatibility bug risk:** `streamlit-mic-recorder` in browsers commonly captures WebM/Opus or Ogg audio unless converted, whereas `wave.open()` and `speech_recognition.AudioFile()` only natively read WAV/AIFF/FLAC. Because `av` (PyAV) is already installed, `backend/speech.py` can decode non-WAV browser audio into PCM WAV in memory when `wave.open` fails, instead of silently returning `0.0` duration or crashing transcription.
- **Incomplete communication analytics:** `analyze_speech()` currently returns `word_count`, `duration_seconds`, `words_per_minute`, `filler_count`, `pace_feedback`, `filler_feedback`. It does not yet compute:
  - Repeated words detection
  - Long pauses (when segment/pause timing data is actually provided; never invented when absent)
  - Answer completeness & clarity indicators
  - Communication score, strengths, areas for improvement, and practical speaking suggestions

### 3.4 Webcam & Video Module (currently inline in `frontend/app.py`)
- **Coupled to UI:** `create_video_callback()` and `get_video_report()` live inside `frontend/app.py` rather than a dedicated backend/video module.
- **Consent / Privacy gap:** `webrtc_streamer` is called with `desired_playing_state=True` inside the interview dialog without an explicit prior in-app camera permission consent toggle/prompt.
- **Missing posture observation:** Currently checks face visibility, centered framing, and brightness via `haarcascade_frontalface_default.xml`. Basic framing/head-position posture observations (e.g., camera angle/vertical framing consistency, excessive tilt or off-center lean) can be added strictly as limited visual setup observations with explicit privacy disclaimers (no identity recognition, no emotion/personality/honesty inference, no secret recording or video uploads).

### 3.5 Database & Authentication (missing on `complete-interviewace`)
- `backend/database.py` from `origin/feature/navya-database` is not yet merged/present on `complete-interviewace`.
- Even in `origin/feature/navya-database`, there is:
  - No `users` table (registration, login, password hashing via `hashlib.scrypt` / `pbkdf2_hmac`, session tokens, forgot-password reset flow).
  - No `user_id` scoping on `interview_sessions` (required so users can only access their own records).
  - No persistence for `mode` (Daily Practice / Mock / Voice / Video), `difficulty`, `duration_seconds`, `communication_score`, `speech_metrics`, `video_observations`, `resume_context`, `jd_context`, `weaknesses`, or user profile/settings (preferred role, difficulty, theme mode).

### 3.6 Frontend (`frontend/app.py`)
- Currently a single 1,532-line file with only 4 pages (`Dashboard`, `Daily Practice`, `AI Mock Interview`, `Insights`).
- **Missing required pages (14 total required):**
  1. Landing Page
  2. Login Page
  3. Registration Page
  4. Forgot Password Page
  5. Dashboard
  6. Daily Practice
  7. Mock Interview
  8. Voice Interview
  9. Video Interview
  10. Interview Results
  11. Interview History
  12. Performance Analytics
  13. User Profile
  14. Settings
- **Other UI gaps:**
  - `st.session_state.evaluation_only = True` (line 1162) is dead state—never checked.
  - Light/dark mode toggle is missing (CSS hardcodes light mode `#f5f7fc`).
  - No PDF report download button or generator.
  - No persistent database saving or loading of past interviews.
  - `interview_dialog()` uses a modal dialog which works well for video, but should also integrate cleanly with dedicated Voice Interview, Video Interview, and Results pages without losing state.

### 3.7 Documentation & Testing
- `README.md` is a 2-line stub.
- Missing `ARCHITECTURE.md`, `SETUP_GUIDE.md`, `TESTING.md`.
- No tests exist on `complete-interviewace`.

---

## 4. Proposed Architecture & Changes (Preserving Existing Work)

### 4.1 Preservation Strategy
1. **Backup first:** Before major edits, back up existing `frontend/app.py` and `backend/*` snapshots or verify clean recovery via git history.
2. **Integrate `origin/feature/navya-database`:** Port `backend/database.py` and `tests/test_database.py` into `complete-interviewace`, keeping all existing public function signatures (`initialize_database`, `create_interview_session`, `save_interview_answer`, `save_evaluation`, `complete_interview_session`, `get_interview_history`, `get_interview_details`) backward-compatible via optional parameters (`user_id=None`, `mode=None`, `difficulty=None`, etc.) while adding user auth & extended fields cleanly.
3. **Preserve `backend/main.py`:** Keep the CLI workflow functional.
4. **Preserve Gemini & Voice modules:** Keep `evaluate_answer(question, answer, role)` compatible while extending it with optional parameters (`difficulty`, `resume_text`, `job_description`, `weaknesses` output) and adding question/follow-up generation helpers. Consolidate `backend/speech.py` and `backend/voice_interviewer.py` without breaking existing function names.

### 4.2 Planned Modular Structure

```text
INTERVIEWACE/
├── backend/
│   ├── __init__.py
│   ├── config.py                 # Safe env loading + validation helpers
│   ├── database.py               # Ported & extended SQLite schema (users, sessions, answers, settings)
│   ├── auth.py                   # Registration, PBKDF2/scrypt password hashing, login, session & reset tokens
│   ├── questions.py              # Expanded static bank + Beginner/Intermediate/Advanced + AI/resume/JD/follow-up Qs
│   ├── ai_evaluator.py           # Existing Gemini evaluator + weaknesses + follow-up/question generation
│   ├── speech.py                 # Audio duration, WAV/WebM->WAV conversion via PyAV, STT via SpeechRecognition
│   ├── voice_interviewer.py      # Spoken question/feedback synthesis (gTTS) + unified STT wrapper
│   ├── communication_analytics.py# Real transcript/timing analytics (WPM, fillers, repeats, pauses, completeness, score)
│   ├── video_observer.py         # Extracted OpenCV Haar Cascade face/framing/lighting/posture-framing observer
│   ├── resume_parser.py          # PDF/TXT resume & JD text extraction using PyMuPDF
│   ├── pdf_report.py             # Downloadable PDF interview report generator (using PyMuPDF or fpdf2)
│   └── main.py                   # Preserved CLI entry point
├── frontend/
│   ├── app.py                    # Main Streamlit router, theme manager (light/dark), auth gate & sidebar
│   ├── styles.py                 # Consistent light/dark CSS design system
│   └── pages/                    # Clean modular page renderers for all 14 required pages
├── tests/
│   ├── test_database.py          # Ported + expanded DB & user-scoping tests
│   ├── test_auth.py              # Password hashing, registration, login, reset tests
│   ├── test_questions.py         # Role, difficulty, count & mock tests
│   ├── test_ai_evaluator.py      # Mocked Gemini parsing, validation & error-handling tests
│   ├── test_communication.py     # Real transcript analytics & edge-case tests
│   ├── test_speech.py            # Audio duration, WAV handling & error-handling tests
│   ├── test_video_observer.py    # Frame processing & report math tests
│   └── test_pdf_report.py        # PDF byte output & header validation tests
├── PROJECT_AUDIT.md
├── ARCHITECTURE.md
├── SETUP_GUIDE.md
├── TESTING.md
├── README.md
└── requirements.txt
```

### 4.3 Planned Implementation Phases
- **Phase 3–4:** Fix config import safety, audio format handling, and question count mismatches; bring in `backend/database.py` from `origin/feature/navya-database`.
- **Phase 5:** Extend SQLite schema (`users`, `password_reset_tokens`, user-scoped `interview_sessions`, extended `interview_answers` with `weaknesses`, `speech_metrics`, `mode`, `difficulty`, `duration_seconds`, `video_observations`); implement `backend/auth.py`.
- **Phase 6–7:** Enhance `backend/ai_evaluator.py`, `backend/questions.py`, and `backend/resume_parser.py` for Beginner/Intermediate/Advanced, 5–10 questions, follow-up questions, and resume/JD-based questions.
- **Phase 8–9:** Consolidate `backend/speech.py` & `backend/voice_interviewer.py`, build `backend/communication_analytics.py`, extract `backend/video_observer.py` with explicit user consent & privacy safeguards, and build `backend/pdf_report.py`.
- **Phase 10:** Refactor `frontend/app.py` into clean modular views covering all 14 required pages, light/dark mode, charts, history, results, and PDF download while preserving the existing `Daily Practice` and `AI Mock Interview` experience.
- **Phase 11–12:** Run comprehensive automated tests + live Streamlit verification, fix all discovered bugs, and finalize all documentation (`README.md`, `ARCHITECTURE.md`, `SETUP_GUIDE.md`, `TESTING.md`).

---

## 5. Approval & Confirmation Checkpoints

Before proceeding to implementation, please confirm:
1. **Approval of the modular plan above** (bringing in `backend/database.py` from `origin/feature/navya-database` onto `complete-interviewace`, extending SQLite tables for user authentication & analytics, and modularizing `frontend/app.py` into `frontend/pages/*` while preserving all existing features).
2. **Forgot Password mechanism:** Since this is a local Streamlit + SQLite app without an external SMTP email service configured, is a **local security-question / recovery-code reset flow** (displayed safely on registration or verified via user-chosen security question, with hashed answers/tokens) acceptable for the Forgot Password page?
3. **PDF Library:** `PyMuPDF` (`pymupdf`) is already installed and works on Python 3.14.2, or we can check/install `fpdf2` if preferred. Using `PyMuPDF` requires zero new dependencies.
