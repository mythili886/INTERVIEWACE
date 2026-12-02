import threading
import time

import streamlit as st

from backend import (
    ai_evaluator,
    auth,
    communication_analytics,
    database,
    questions as question_bank,
    video_observer,
)

PUBLIC_PAGES = ["Landing", "Login", "Register", "Forgot Password"]

APP_PAGES = [
    "Dashboard",
    "Daily Practice",
    "Mock Interview",
    "Voice Interview",
    "Video Interview",
    "Interview Results",
    "Interview History",
    "Performance Analytics",
    "User Profile",
    "Settings",
]


def init_session_state() -> None:
    """Initialize all Streamlit session state keys safely."""
    defaults = {
        "user": None,
        "auth_token": None,
        "public_page": "Landing",
        "page": "Dashboard",
        "theme": "light",
        "mode": "Daily Practice",
        "role": "Python Developer",
        "difficulty": "Intermediate",
        "questions": [],
        "question_source": "question_bank",
        "question_warning": None,
        "question_index": 0,
        "results": [],
        "current_result": None,
        "followup_question": None,
        "followup_used": False,
        "db_session_id": None,
        "selected_result_session_id": None,
        "start_time": None,
        "interview_started": False,
        "show_interview_dialog": False,
        "resume_text": "",
        "job_description": "",
        "last_audio_id": None,
        "last_audio_bytes": None,
        "answer_audio_duration": 0.0,
        "speech_metrics": None,
        "camera_permission_granted": False,
        "camera_active": False,
        "video_stats": video_observer.init_video_stats(),
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value.copy() if isinstance(value, dict) else value

    if "video_lock" not in st.session_state:
        st.session_state.video_lock = threading.Lock()

    # Attempt session restore from query param token if not yet authenticated
    if st.session_state.user is None:
        token = st.query_params.get("token")
        if token:
            restored_user = auth.verify_session(token)
            if restored_user:
                st.session_state.user = restored_user
                st.session_state.auth_token = token
                st.session_state.theme = restored_user.get("theme", "light")
                st.session_state.role = restored_user.get("target_role", "Python Developer")
                st.session_state.difficulty = restored_user.get("preferred_difficulty", "Intermediate")
                st.session_state.camera_permission_granted = bool(
                    restored_user.get("camera_consent", 0)
                )
            else:
                try:
                    del st.query_params["token"]
                except Exception:
                    pass


def set_authenticated_user(user: dict, token: str) -> None:
    """Store authenticated user and token in session and query params."""
    st.session_state.user = user
    st.session_state.auth_token = token
    st.session_state.theme = user.get("theme", "light")
    st.session_state.role = user.get("target_role", "Python Developer")
    st.session_state.difficulty = user.get("preferred_difficulty", "Intermediate")
    st.session_state.camera_permission_granted = bool(user.get("camera_consent", 0))
    st.session_state.page = "Dashboard"
    st.query_params["token"] = token


def logout_current_user() -> None:
    """Clear auth session from DB, session state, and query params."""
    if st.session_state.get("auth_token"):
        auth.logout_user(st.session_state.auth_token)
    st.session_state.user = None
    st.session_state.auth_token = None
    st.session_state.questions = []
    st.session_state.results = []
    st.session_state.current_result = None
    st.session_state.db_session_id = None
    st.session_state.selected_result_session_id = None
    st.session_state.interview_started = False
    st.session_state.show_interview_dialog = False
    st.session_state.camera_active = False
    st.session_state.public_page = "Landing"
    try:
        del st.query_params["token"]
    except Exception:
        pass


def reset_active_interview_state() -> None:
    """Reset active in-progress interview state without logging out."""
    st.session_state.questions = []
    st.session_state.question_index = 0
    st.session_state.results = []
    st.session_state.current_result = None
    st.session_state.followup_question = None
    st.session_state.followup_used = False
    st.session_state.db_session_id = None
    st.session_state.start_time = None
    st.session_state.interview_started = False
    st.session_state.show_interview_dialog = False
    st.session_state.last_audio_id = None
    st.session_state.last_audio_bytes = None
    st.session_state.answer_audio_duration = 0.0
    st.session_state.speech_metrics = None
    st.session_state.camera_active = False
    st.session_state.video_stats = video_observer.init_video_stats()


def start_interview_session(
    mode: str,
    role: str,
    difficulty: str = "Intermediate",
    count: int = 5,
    resume_text: str = "",
    job_description: str = "",
    use_ai: bool = True,
) -> None:
    """Generate questions, create a SQLite session, and initialize interview state."""
    user = st.session_state.get("user")
    user_id = user["id"] if user else None

    reset_active_interview_state()

    qs, source, warning = question_bank.get_interview_questions(
        role=role,
        difficulty=difficulty,
        count=count,
        resume_text=resume_text,
        job_description=job_description,
        use_ai=use_ai,
    )

    session_id = database.create_interview_session(
        role=role,
        user_id=user_id,
        mode=mode,
        difficulty=difficulty,
        question_count=len(qs),
        resume_summary=resume_text[:1000] if resume_text else "",
        job_description=job_description[:1000] if job_description else "",
    )

    st.session_state.mode = mode
    st.session_state.role = role
    st.session_state.difficulty = difficulty
    st.session_state.questions = qs
    st.session_state.question_source = source
    st.session_state.question_warning = warning
    st.session_state.resume_text = resume_text or ""
    st.session_state.job_description = job_description or ""
    st.session_state.db_session_id = session_id
    st.session_state.start_time = time.time()
    st.session_state.interview_started = True


def submit_and_evaluate_answer(
    question: str,
    answer: str,
    answer_mode: str = "text",
    audio_duration_seconds: float = 0.0,
    is_followup: bool = False,
) -> dict:
    """
    Save the candidate answer to SQLite, evaluate via Gemini, run real communication
    analytics, save evaluation to SQLite, and return the enriched result dict.
    """
    role = st.session_state.role
    difficulty = st.session_state.difficulty
    session_id = st.session_state.db_session_id
    question_number = len(st.session_state.results) + 1

    answer_id = None
    if session_id is not None:
        answer_id = database.save_interview_answer(
            session_id=session_id,
            question_number=question_number,
            question=question,
            answer=answer,
            answer_mode=answer_mode,
            audio_duration_seconds=audio_duration_seconds,
            is_followup=is_followup,
        )

    evaluation = ai_evaluator.evaluate_answer(
        question=question,
        answer=answer,
        role=role,
        difficulty=difficulty,
        resume_text=st.session_state.get("resume_text", ""),
        job_description=st.session_state.get("job_description", ""),
    )

    speech_metrics = communication_analytics.analyze_communication(
        transcript=answer,
        duration_seconds=audio_duration_seconds if audio_duration_seconds > 0 else None,
    )

    enriched = dict(evaluation)
    enriched["question"] = question
    enriched["candidate_answer"] = answer
    enriched["answer_mode"] = answer_mode
    enriched["is_followup"] = is_followup
    enriched["speech_metrics"] = speech_metrics

    if answer_id is not None:
        database.save_evaluation(answer_id, enriched)

    st.session_state.current_result = enriched
    st.session_state.results.append(enriched)
    st.session_state.speech_metrics = speech_metrics
    return enriched


def finalize_interview_session() -> int | None:
    """Complete the SQLite interview session with real duration, comm score, and summary."""
    session_id = st.session_state.get("db_session_id")
    if session_id is None:
        return None

    elapsed = (
        time.time() - st.session_state.start_time
        if st.session_state.get("start_time")
        else 0.0
    )
    results = st.session_state.get("results", [])
    comm_summary = communication_analytics.aggregate_session_communication(results)
    comm_score = comm_summary.get("average_communication_score")

    video_obs = None
    if st.session_state.get("mode") == "Video Interview":
        video_obs = video_observer.get_video_report(
            st.session_state.video_stats,
            st.session_state.video_lock,
        )

    overall_feedback = ai_evaluator.generate_overall_summary(
        role=st.session_state.role,
        difficulty=st.session_state.difficulty,
        qa_results=results,
        communication_summary=comm_summary,
    )

    database.complete_interview_session(
        session_id=session_id,
        duration_seconds=elapsed,
        communication_score=comm_score,
        video_observations=video_obs,
        overall_feedback=overall_feedback,
    )

    st.session_state.selected_result_session_id = session_id
    st.session_state.interview_started = False
    st.session_state.camera_active = False
    return session_id
