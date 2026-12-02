# INTERVIEWACE — Testing Guide

## 1. Test Suites

All automated tests live under `tests/` and use isolated temporary SQLite databases (`tempfile.TemporaryDirectory`) so real user data in `data/interviewace.db` is never altered.

| Test File | Coverage |
|---|---|
| `tests/test_database.py` | SQLite initialization, sessions, answers, evaluations, history, foreign keys |
| `tests/test_auth.py` | PBKDF2 password hashing, login/logout, session tokens, password resets, user isolation |
| `tests/test_ai_and_questions.py` | Role/difficulty mapping, 10-question banks, mocked Gemini evaluation & error handling, resume parser |
| `tests/test_media_and_reports.py` | Real communication analytics, WAV + Ogg/Opus->WAV PyAV audio conversion, video observer stats, PyMuPDF PDF generation |
| `tests/test_ui_integration.py` | Streamlit `AppTest` rendering across all 14 public & authenticated pages |

## 2. Running Tests

Run the entire automated test suite:

```powershell
.\.venv-1\Scripts\python.exe -m unittest discover -s tests -v
```

Run a specific module's tests:

```powershell
.\.venv-1\Scripts\python.exe -m unittest tests/test_auth.py -v
```

## 3. Manual End-to-End Verification Checklist

1. **Startup:** Run `.\.venv-1\Scripts\python.exe -m streamlit run frontend/app.py`.
2. **Auth:** Register a new account with a security question, sign out, test Forgot Password, and sign back in.
3. **Settings & Theme:** Toggle Light/Dark mode in the sidebar or Settings page and verify persistence.
4. **Daily Practice & Mock Interview:** Upload a PDF/TXT resume, paste a JD, start an interview, evaluate an answer, and test an AI follow-up question.
5. **Voice & Video Interview:** Grant mic/camera permissions, record an audio answer, confirm audio playback + transcription, and verify camera metrics update.
6. **Results, History & PDF:** Complete an interview, open Interview Results, download the PDF report, and inspect Performance Analytics charts.
