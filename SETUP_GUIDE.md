# INTERVIEWACE — Setup Guide

## 1. Prerequisites

- Python `3.11+` (verified on Python `3.14.2` in `.venv-1`)
- A Google Gemini API key from Google AI Studio
- Microphone and/or webcam (optional, required only for Voice/Video Interview modes)
- Internet access for Gemini API evaluation, `gTTS` voice synthesis, and Google Speech Recognition

## 2. Environment Setup

1. Activate the virtual environment:
   - Windows PowerShell:
     ```powershell
     .\.venv-1\Scripts\Activate.ps1
     ```
2. Install or verify dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Configure `.env` in the repository root (`INTERVIEWACE/.env`):
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-2.5-flash
   ```
   > Never commit `.env` or share API keys in source files or documentation.

## 3. Database Initialization

The SQLite database (`data/interviewace.db`) initializes automatically when the Streamlit app starts. To initialize manually:

```powershell
.\.venv-1\Scripts\python.exe -m backend.database
```

## 4. Running the Application

### Streamlit Web Application
```powershell
.\.venv-1\Scripts\python.exe -m streamlit run frontend/app.py
```

### CLI Practice Runner (Optional)
```powershell
.\.venv-1\Scripts\python.exe -m backend.main
```
