# INTERVIEWACE testing guide

## Run the complete suite

From PowerShell at the repository root:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

The tests mock Gemini responses and use temporary SQLite databases. They do not require a Gemini key, send email, or activate a physical microphone or camera.

## Coverage

| Test file | Coverage |
| --- | --- |
| `tests/test_ai_and_questions.py` | Role and difficulty mapping, curated fallback, structured and fenced Gemini question output, role relevance, malformed/empty/duplicate output, session repeats, follow-ups, answer evaluation, resume parsing |
| `tests/test_auth.py` | Password hashing, login/logout, token expiry, reset-code handling, user isolation |
| `tests/test_database.py` | SQLite initialization and interview/session persistence |
| `tests/test_media_and_reports.py` | Audio conversion and analytics, video observation summaries, PDF reports |
| `tests/test_ui_integration.py` | Public and authenticated page rendering, interview flow, CLI question generation, fallback messaging, URL-token handling |
| `tests/test_video_observer.py` | Webcam callback and frame processing behavior |

## Manual checks

1. Configure a private Gemini key in `.env` and run the application following `SETUP_GUIDE.md`.
2. Start a mock interview with AI questions and verify the role, skills, experience level, difficulty, and mode inform the questions.
3. Temporarily run without Gemini configuration and verify the app identifies its questions as curated fallback questions.
4. Try answer evaluation, an AI follow-up, results, history, analytics, and PDF download.
5. Try voice mode with a microphone and internet access; transcription and TTS use online services.
6. Try video mode only with explicit consent. Frames are sent to the app server for processing; aggregate observations can be stored with the completed interview.

Do not describe a physical camera or microphone check as passed unless it was actually performed.
