# INTERVIEWACE setup guide

## Prerequisites

- Python supported by the packages listed in `requirements.txt` (the project virtual environment currently uses Python 3.13).
- Internet access for Gemini, Google Speech Recognition, and gTTS features.
- A microphone or webcam is optional; grant browser permission only when using the related interview mode.

## Create an environment

From PowerShell in the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, run the interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Gemini configuration

Create a root-level `.env` file:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

`backend/config.py` loads these settings. `GEMINI_MODEL` is optional and has a code-defined default. Do not commit the `.env` file or paste real credentials into issue reports or documentation. Without a key, dynamic question generation uses the curated bank. Answer evaluation and AI summaries require Gemini.

## Database initialization and location

The app initializes SQLite automatically at startup. The database file is `data/interviewace.db`, relative to the repository root. `backend/database.py` creates the `data` directory when it opens a connection and initializes missing tables. To initialize it manually:

```powershell
.\.venv\Scripts\python.exe -m backend.database
```

Do not delete or replace an existing database to troubleshoot setup. The automated tests use temporary databases.

## Start the app

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

Open `http://localhost:8501`. Browser webcam access requires localhost or HTTPS and a user permission grant. For a hosted deployment, camera frames are processed by the server running the app.

The optional CLI runner is:

```powershell
.\.venv\Scripts\python.exe -m backend.main
```

## Password recovery status

The public Forgot Password page currently displays an unavailable notice. No verified email delivery integration is configured, so the app does not expose reset codes or claim that email was sent.
