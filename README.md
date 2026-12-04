# INTERVIEWACE — AI Interview Practice

INTERVIEWACE is a Python and Streamlit application for role-focused interview practice. It combines curated questions with optional Gemini-generated question sets, answer feedback, voice practice, opt-in camera framing observations, interview history, analytics, and PDF reports.

## Features

- Custom account registration and login with PBKDF2 password hashing, hashed database session tokens, expiry checks, and logout revocation.
- Public password recovery is currently disabled because the project has no verified account-owner delivery channel.
- Four interview roles: Python Developer, Java Developer, Web Developer, and Data Analyst. Difficulty choices are Beginner, Intermediate, and Advanced.
- Daily Practice, Mock, Voice, and Video interview modes. Gemini question generation is the primary source when configured and a valid question set is returned; otherwise the app uses its curated role and difficulty bank and displays a fallback notice.
- Questions can use selected role, experience level, difficulty, interview mode, candidate-entered skills, and (where the mode supports it) resume and job-description text. Follow-up generation receives the current answer and interview context.
- Gemini answer evaluation and session summaries. Evaluation errors are surfaced to the user; they are not replaced with fabricated scores.
- When AI question generation, follow-ups, or evaluation are used, relevant candidate-provided context (skills, resume/JD excerpts, questions, and answers) is sent to the configured Gemini service.
- Voice questions and coaching via gTTS; browser microphone recording and transcription via SpeechRecognition. These services require network access.
- Optional camera framing observations. With consent, webcam frames are sent through WebRTC to the server running the app and processed there with OpenCV. The application database stores aggregate observations with a completed interview, not raw video frames. Hosting infrastructure and network paths may have their own retention policies.
- User-scoped interview history, progress analytics, and downloadable PDF reports.
- Light and dark appearance themes and custom sidebar navigation.

Question categories are selected to fit the role and level; an interview is not guaranteed to include every category. Generated questions are validated, and malformed, duplicate, or unrelated output falls back to curated questions.

## Requirements

- A Python version supported by the packages in `requirements.txt`.
- Internet access for Gemini question generation/evaluation, gTTS, and Google Speech Recognition.
- Microphone and webcam access are optional and only needed for the corresponding interview modes.
- Camera use in a browser requires a secure context (normally HTTPS, or localhost) and explicit browser permission.

The requirements file declares direct runtime imports. It includes a minimum Streamlit and streamlit-webrtc version and pins OpenCV; most other package versions are not locked, so a fresh install may resolve newer releases.

## Installation and configuration

From PowerShell at the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a `.env` file in the project root for Gemini features:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

Keep `.env` private and out of version control. The application loads settings through `backend/config.py`; `GEMINI_MODEL` is optional and has a code-defined default. Without a configured Gemini key, question generation uses the curated question bank; answer evaluation and AI summaries require Gemini and may report an error.

## Run the application

```powershell
python -m streamlit run frontend/app.py
```

The app is available at `http://localhost:8501` by default. `backend/main.py` also contains a five-question command-line practice runner that uses Gemini-generated questions when available, reports curated fallback use, and keeps Gemini answer evaluation.

## Database

SQLite data is stored at `data/interviewace.db`, relative to the repository root. On app startup, `backend/database.py` creates the data directory and initializes missing tables. Existing database records are not replaced by normal startup. Tests use temporary databases.

## Project structure

```text
backend/                 Authentication, SQLite, AI, question bank, media, analytics, reports
frontend/app.py          Streamlit entry point, sidebar and page routing
frontend/state.py        Session state and interview lifecycle
frontend/styles.py       Shared light/dark presentation styles
frontend/pages/          Public, dashboard, interview, and analytics pages
tests/                   unittest coverage, including Streamlit AppTest integration
ARCHITECTURE.md           Module responsibilities and data flow
SETUP_GUIDE.md            Environment and run instructions
TESTING.md                Test commands and coverage
```

## Run tests

```powershell
python -B -m unittest discover -s tests -v
```

The suite mocks Gemini calls and isolates database tests in temporary directories. No real API key, email, or camera is needed for automated tests.

## Current limitations

- Self-service password recovery is unavailable until a verified email or other account-owner-controlled delivery channel is configured. The public page does not issue or display reset codes.
- Exact dependency resolution is not locked for every package; installations may differ as upstream releases change.
- Speech recognition and speech synthesis rely on external online services. Review their respective privacy and availability terms before using voice mode with sensitive content.
- Camera frames are transmitted to the app server for processing. The app code does not save raw frames, but completed interview records retain aggregate camera observations in SQLite.
- The curated question bank covers the four listed roles. Gemini output is limited by the provided context and should be reviewed as practice material, not as a guarantee of real employer interview questions.
