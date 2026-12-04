# INTERVIEWACE — Current project audit

This file replaces the outdated implementation snapshot previously kept here. For setup and test commands, see [SETUP_GUIDE.md](SETUP_GUIDE.md) and [TESTING.md](TESTING.md); [ARCHITECTURE.md](ARCHITECTURE.md) documents module responsibilities.

## Current application

- Python and Streamlit UI with custom sidebar routing across public, interview, dashboard, profile, settings, history, results, and analytics pages.
- Authentication and session handling live in `backend/auth.py` and `frontend/state.py`. Passwords and session tokens are hashed for database storage. Raw authentication tokens stay in server-side Streamlit session state; URL tokens are removed and ignored.
- SQLite persistence lives in `backend/database.py`, with the default database at `data/interviewace.db`.
- Gemini integration in `backend/ai_evaluator.py` handles interview question generation, answer evaluation, contextual follow-ups, and overall summaries. `backend/questions.py` keeps the curated question bank and uses it when question generation is unavailable or fails validation.
- Voice interaction uses gTTS, PyAV, and Google Speech Recognition. These components require network access for synthesis/transcription.
- Opt-in webcam frames are transported through WebRTC to the app server and processed there with OpenCV. Aggregate observations may be persisted with completed interviews; raw frames are not written to the application database.
- PDF reports and analytics are generated from persisted interview results.

## Known limitations

- Public self-service password recovery is disabled because no verified account-owner delivery channel is configured.
- Most package versions in `requirements.txt` are not pinned; exact dependency resolution can vary between installs.
- Speech services rely on external providers. Webcam behavior depends on browser permissions, HTTPS or localhost, and network connectivity to the app server.
- Dynamic questions depend on Gemini availability and response quality. Generated content is practice material, not a representation of questions from a named employer.

## Safety boundaries

The application should not expose API keys, passwords, reset codes, or raw authentication tokens. Tests should use mocks for Gemini and temporary databases. Changes to authentication, database schema, answer scoring, media processing, and report contents require separate review and are outside the question-generation enhancement documented for this task.
