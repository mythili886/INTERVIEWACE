# INTERVIEWACE — Practise Before the Real Interview

INTERVIEWACE is an AI-powered mock interview preparation platform built with Python, Streamlit, Google Gemini, SQLite, SpeechRecognition, gTTS, OpenCV, and PyMuPDF.

## Features

- **14 Complete Pages:** Landing, Login, Registration, Forgot Password, Dashboard, Daily Practice, Mock Interview, Voice Interview, Video Interview, Interview Results, Interview History, Performance Analytics, User Profile, and Settings.
- **Secure Authentication & Persistence:** PBKDF2-HMAC-SHA256 password hashing, token-based sessions, local password recovery (security question or 6-digit reset code), and user-scoped SQLite storage.
- **Gemini AI Interview Engine:** Supports Python Developer, Java Developer, Web Developer, and Data Analyst roles across Beginner, Intermediate, and Advanced difficulties (5–10 questions), plus resume/JD-tailored questions, follow-up questions, and structured evaluation (`score`, `rating`, `verdict`, `strengths`, `weaknesses`, `improvements`, `feedback`, `sample_answer`, `coach_message`).
- **Voice Interview & Real Communication Analytics:** Spoken questions via `gTTS`, browser mic recording with playback and automatic WAV/Opus conversion via `PyAV`, Google Speech Recognition transcription, and real transcript analytics (WPM when timed, filler words, repeated words, completeness, clarity indicators, communication score).
- **Privacy-First Video Interview:** Explicit camera permission gate, start/stop controls, and local OpenCV Haar Cascade observations for face visibility, centered framing, lighting, and head-and-shoulders framing posture — with zero secret recording, video uploads, identity recognition, or emotion/honesty inference.
- **Reports & Analytics:** Progress charts, user-specific history, and downloadable multi-page PDF interview reports.
- **Light & Dark Mode:** Persistent theme switcher across all pages.

## Technology Stack

- **Frontend:** Streamlit (`streamlit`, `streamlit-webrtc`, `streamlit-mic-recorder`, `pandas`)
- **AI Engine:** Google Gemini (`google-genai`)
- **Database:** SQLite (`sqlite3`)
- **Audio / Speech:** `gTTS`, `SpeechRecognition`, `av` (PyAV)
- **Video / Documents:** `opencv-python-headless`, `pymupdf`, `Pillow`, `numpy`

## Folder Structure

```text
INTERVIEWACE/
├── backend/
│   ├── ai_evaluator.py
│   ├── auth.py
│   ├── communication_analytics.py
│   ├── config.py
│   ├── database.py
│   ├── main.py
│   ├── pdf_report.py
│   ├── questions.py
│   ├── resume_parser.py
│   ├── speech.py
│   ├── video_observer.py
│   └── voice_interviewer.py
├── frontend/
│   ├── app.py
│   ├── state.py
│   ├── styles.py
│   └── pages/
│       ├── analytics_pages.py
│       ├── dashboard_pages.py
│       ├── interview_pages.py
│       └── public_pages.py
├── tests/
│   ├── test_ai_and_questions.py
│   ├── test_auth.py
│   ├── test_database.py
│   ├── test_media_and_reports.py
│   └── test_ui_integration.py
├── ARCHITECTURE.md
├── PROJECT_AUDIT.md
├── SETUP_GUIDE.md
├── TESTING.md
├── README.md
└── requirements.txt
```

## Installation & Setup

1. Activate your virtual environment and install dependencies:
   ```powershell
   .\.venv-1\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Add your Gemini API key to `.env` in the project root:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```
3. Run the Streamlit web application:
   ```powershell
   .\.venv-1\Scripts\python.exe -m streamlit run frontend/app.py
   ```

## Screenshots

- Launch the app at `http://localhost:8501` to view the Landing Page, Light/Dark Dashboard, Mock/Voice/Video Interview interfaces, Interview Results, and Performance Analytics charts.

## Known Limitations

- **Speech Recognition & TTS:** Uses `SpeechRecognition` (`recognize_google`) and `gTTS`, both of which require an active internet connection.
- **Long Pause Detection:** Single-clip browser recordings do not emit word-level timestamps; therefore, `long_pauses_count` is only calculated when segment/pause timing data is supplied and is explicitly marked unavailable otherwise.
- **Password Recovery:** Designed for local/self-hosted deployments using security questions or locally displayed 6-digit reset codes (no external SMTP mail server is configured).
- **Webcam Observations:** Uses OpenCV Haar Cascade frontal-face detection for basic camera setup observations (visibility, centering, brightness, and framing posture) and is affected by lighting or webcam angle.
