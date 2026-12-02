
import re
import time
import threading
from io import BytesIO

import cv2
import streamlit as st

from gtts import gTTS
from streamlit_webrtc import webrtc_streamer
from streamlit_mic_recorder import mic_recorder

from backend.questions import (
    get_roles,
    get_questions,
    get_mock_questions
)

from backend.ai_evaluator import evaluate_answer
from backend.speech import (
    transcribe_audio,
    get_audio_duration,
    analyze_speech
)


# =========================================================
# PAGE CONFIG
# =========================================================

st.set_page_config(
    page_title="INTERVIEWACE",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =========================================================
# SESSION STATE
# =========================================================

DEFAULTS = {
    "page": "Dashboard",
    "mode": "Daily Practice",
    "role": "Python Developer",
    "difficulty": "Medium",
    "questions": [],
    "question_index": 0,
    "results": [],
    "current_result": None,
    "show_setup": False,
    "show_interview_dialog": False,
    "interview_started": False,
    "start_time": None,
    "video_stats": {
        "frames": 0,
        "face_frames": 0,
        "centered_frames": 0,
        "brightness_total": 0.0
    },
    "last_audio_id": None,
    "answer_audio_duration": 0.0,
    "speech_metrics": None
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value.copy() if isinstance(value, dict) else value

if "video_lock" not in st.session_state:
    st.session_state.video_lock = threading.Lock()


# =========================================================
# DESIGN SYSTEM
# =========================================================

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background: #f5f7fc;
    color: #17233d;
}

.block-container {
    max-width: 1500px;
    padding: 1.5rem 2rem 3rem;
}

#MainMenu, footer {
    visibility: hidden;
}

header[data-testid="stHeader"] {
    background: transparent;
}

h1, h2, h3 {
    color: #17233d;
}

.brand {
    font-size: 28px;
    font-weight: 800;
    color: #2168d5;
    padding: 12px 0 24px;
}

.topbar {
    background: white;
    border: 1px solid #e6ebf4;
    padding: 18px 25px;
    border-radius: 16px;
    margin-bottom: 25px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.muted {
    color: #78869d;
}

.hero {
    background: linear-gradient(120deg, #ffffff 0%, #eaf1ff 100%);
    border: 1px solid #e2eaf8;
    padding: 42px;
    border-radius: 24px;
    min-height: 350px;
}

.eyebrow {
    display: inline-block;
    background: #e7efff;
    color: #2168d5;
    border-radius: 30px;
    padding: 9px 15px;
    font-size: 12px;
    font-weight: 800;
    margin-bottom: 18px;
}

.hero h1 {
    font-size: clamp(34px, 4vw, 53px);
    font-weight: 800;
    line-height: 1.12;
    letter-spacing: -1.8px;
    margin: 0 0 18px;
}

.hero h1 span {
    color: #2168d5;
}

.hero p {
    color: #6e7c94;
    font-size: 16px;
    line-height: 1.8;
}

.preview-panel {
    background: linear-gradient(145deg, #e4edff, #f6f8ff);
    border-radius: 24px;
    padding: 20px;
    min-height: 350px;
    display: flex;
    align-items: center;
}

.preview-inner {
    background: white;
    border-radius: 18px;
    padding: 28px;
    width: 100%;
    box-shadow: 0 10px 35px rgba(30, 70, 130, 0.08);
}

.preview-question {
    background: #f3f6ff;
    border: 1px solid #e5ebf8;
    border-radius: 14px;
    padding: 18px;
    line-height: 1.6;
    font-weight: 600;
}

.wave {
    color: #2168d5;
    text-align: center;
    font-size: 28px;
    letter-spacing: 5px;
    padding: 18px;
}

.feature-card {
    background: white;
    border: 1px solid #e4eaf4;
    border-radius: 18px;
    padding: 22px;
    min-height: 175px;
}

.feature-card h3 {
    font-size: 18px;
    margin-top: 12px;
}

.feature-card p {
    color: #75829a;
    font-size: 14px;
    line-height: 1.7;
}

.feature-icon {
    font-size: 30px;
}

.panel {
    background: white;
    border: 1px solid #e4eaf4;
    border-radius: 17px;
    padding: 20px;
}

.video-panel {
    background: #111827;
    border-radius: 17px;
    padding: 10px;
    color: white;
}

.chat-bubble {
    background: #f0f4ff;
    border: 1px solid #e3eaf9;
    border-radius: 13px;
    padding: 13px;
    margin-bottom: 10px;
    color: #243653;
}

.feedback-good {
    background: #eaf8f0;
    border: 1px solid #ccebd8;
    border-radius: 13px;
    padding: 15px;
}

.feedback-bad {
    background: #fff1f0;
    border: 1px solid #ffd9d6;
    border-radius: 13px;
    padding: 15px;
}

.feedback-neutral {
    background: #eef4ff;
    border: 1px solid #d9e6ff;
    border-radius: 13px;
    padding: 15px;
}

.stButton > button {
    background: #2168d5;
    color: white;
    border: none;
    border-radius: 11px;
    min-height: 43px;
    font-weight: 700;
}

.stButton > button:hover {
    background: #1555b8;
    color: white;
    border: none;
}

.stProgress > div > div > div > div {
    background: #2168d5;
}

div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e4eaf4;
    padding: 15px;
    border-radius: 14px;
}

[data-testid="stSidebar"] {
    background: #172033;
}

[data-testid="stSidebar"] * {
    color: #eef3ff;
}

[data-testid="stSidebar"] .stRadio label {
    color: #eef3ff;
}

.footer {
    color: #8793a7;
    text-align: center;
    padding: 30px;
    font-size: 13px;
}

</style>
""", unsafe_allow_html=True)


# =========================================================
# SPEECH GENERATION
# =========================================================

@st.cache_data(show_spinner=False)
def generate_speech(text):
    buffer = BytesIO()

    tts = gTTS(
        text=text,
        lang="en",
        slow=False
    )

    tts.write_to_fp(buffer)
    buffer.seek(0)

    return buffer.getvalue()


# =========================================================
# WEBCAM OBSERVATION
# =========================================================

def create_video_callback(stats, lock):

    face_detector = cv2.CascadeClassifier(
        cv2.data.haarcascades
        + "haarcascade_frontalface_default.xml"
    )

    def video_callback(frame):

        image = frame.to_ndarray(format="bgr24")

        gray = cv2.cvtColor(
            image,
            cv2.COLOR_BGR2GRAY
        )

        faces = face_detector.detectMultiScale(
            gray,
            scaleFactor=1.2,
            minNeighbors=5,
            minSize=(60, 60)
        )

        height, width = gray.shape

        brightness = float(gray.mean())

        face_found = len(faces) > 0
        centered = False

        if face_found:

            largest_face = max(
                faces,
                key=lambda item: item[2] * item[3]
            )

            x, y, w, h = largest_face

            face_center_x = x + w / 2
            face_center_y = y + h / 2

            centered = (
                0.25 * width <= face_center_x <= 0.75 * width
                and
                0.15 * height <= face_center_y <= 0.85 * height
            )

        with lock:

            stats["frames"] += 1

            if face_found:
                stats["face_frames"] += 1

            if centered:
                stats["centered_frames"] += 1

            stats["brightness_total"] += brightness

        return frame

    return video_callback


def get_video_report():

    stats = st.session_state.video_stats

    with st.session_state.video_lock:
        frames = stats["frames"]
        face_frames = stats["face_frames"]
        centered_frames = stats["centered_frames"]
        brightness_total = stats["brightness_total"]

    if frames == 0:
        return {
            "face_visibility": 0,
            "centered_framing": 0,
            "brightness": 0
        }

    return {
        "face_visibility": round(
            face_frames / frames * 100
        ),
        "centered_framing": round(
            centered_frames / frames * 100
        ),
        "brightness": round(
            brightness_total / frames
        )
    }


# =========================================================
# START SESSION
# =========================================================

def start_session(mode, role, difficulty="Mixed", count=5):

    st.session_state.mode = mode
    st.session_state.role = role
    st.session_state.difficulty = difficulty

    if mode == "AI Mock Interview":
        st.session_state.questions = get_mock_questions(role)
    else:
        st.session_state.questions = get_questions(
            role,
            difficulty,
            count
        )

    st.session_state.question_index = 0
    st.session_state.results = []
    st.session_state.current_result = None
    st.session_state.start_time = time.time()
    st.session_state.last_audio_id = None
    st.session_state.answer_audio_duration = 0.0
    st.session_state.speech_metrics = None

    st.session_state.video_stats = {
        "frames": 0,
        "face_frames": 0,
        "centered_frames": 0,
        "brightness_total": 0.0
    }

    st.session_state.interview_started = True

    if mode == "AI Mock Interview":
        st.session_state.show_interview_dialog = True
        st.session_state.page = "AI Mock Interview"
    else:
        st.session_state.page = "Daily Practice"


# =========================================================
# SIDEBAR
# =========================================================

with st.sidebar:

    st.markdown(
        '<div class="brand">✦ InterviewAce</div>',
        unsafe_allow_html=True
    )

    st.caption("AI INTERVIEW PREPARATION")

    selected_page = st.radio(
        "MAIN MENU",
        [
            "Dashboard",
            "Daily Practice",
            "AI Mock Interview",
            "Insights"
        ],
        index=[
            "Dashboard",
            "Daily Practice",
            "AI Mock Interview",
            "Insights"
        ].index(st.session_state.page)
    )

    if selected_page != st.session_state.page:
        st.session_state.page = selected_page

        if selected_page != "AI Mock Interview":
            st.session_state.show_interview_dialog = False

        st.rerun()

    st.divider()

    st.caption("YOUR PREPARATION")

    st.write("📚 Daily learning")
    st.write("🎥 Video interview")
    st.write("🤖 AI feedback")
    st.write("📊 Performance insights")

    st.divider()

    st.caption("InterviewAce · Advanced Edition")


# =========================================================
# TOP HEADER
# =========================================================

st.markdown("""
<div class="topbar">
    <div>
        <b style="font-size:21px;color:#2168d5;">
            ✦ InterviewAce
        </b>
        <div class="muted" style="font-size:12px;">
            Practise Before the Real Interview
        </div>
    </div>
    <div style="color:#71809a;font-size:13px;">
        AI-Powered Interview Coach
    </div>
</div>
""", unsafe_allow_html=True)


# =========================================================
# CENTERED INTERVIEW DIALOG
# =========================================================

@st.dialog(
    "🎥 INTERVIEWACE · LIVE VIDEO INTERVIEW",
    width="large",
    dismissible=False
)
def interview_dialog():

    questions = st.session_state.questions
    index = st.session_state.question_index

    if not questions:
        st.error("No interview questions are available.")
        return

    if index >= len(questions):

        st.success("🎉 Interview completed!")

        results = st.session_state.results

        total_score = sum(
            item["score"] for item in results
        )

        average = (
            total_score / len(results)
            if results else 0
        )

        st.metric(
            "Final Technical Score",
            f"{total_score:.1f}/{len(results) * 10}"
        )

        st.metric(
            "Average Score",
            f"{average:.1f}/10"
        )

        video_report = get_video_report()

        st.subheader("Video Observations")

        st.write(
            f"Face visibility: "
            f"{video_report['face_visibility']}%"
        )

        st.write(
            f"Centered framing: "
            f"{video_report['centered_framing']}%"
        )

        st.info(
            "These are camera setup observations, "
            "not measurements of confidence or stress."
        )

        for number, result in enumerate(results, 1):

            with st.expander(
                f"Question {number} · {result['score']}/10"
            ):

                st.write(result["verdict"])
                st.write(result["feedback"])

                st.write("**Improvements**")

                for item in result["improvements"]:
                    st.write(f"• {item}")

        if st.button(
            "Finish Interview",
            use_container_width=True
        ):

            st.session_state.show_interview_dialog = False
            st.session_state.page = "Insights"
            st.session_state.interview_started = False

            st.rerun()

        return

    question = questions[index]

    st.progress(
        (index + 1) / len(questions)
    )

    st.caption(
        f"{st.session_state.role} · "
        f"Question {index + 1} of {len(questions)}"
    )

    camera_col, coach_col = st.columns(
        [1.65, 1],
        gap="medium"
    )

    with camera_col:

        st.markdown("### 🎥 Your Live Camera")

        st.markdown(
            '<div class="video-panel">',
            unsafe_allow_html=True
        )

        stats = st.session_state.video_stats
        lock = st.session_state.video_lock

        video_context = webrtc_streamer(
            key="interview_camera_advanced",
            video_frame_callback=create_video_callback(
                stats,
                lock
            ),
            rtc_configuration={
                "iceServers": [
                    {
                        "urls": [
                            "stun:stun.l.google.com:19302"
                        ]
                    }
                ]
            },
            media_stream_constraints={
                "video": True,
                "audio": False
            },
            desired_playing_state=True
        )

        st.markdown("</div>", unsafe_allow_html=True)

        if video_context.state.playing:
            st.success("Camera connected")
        else:
            st.warning(
                "Allow camera permission and wait for the video connection."
            )

        video_report = get_video_report()

        v1, v2 = st.columns(2)

        v1.metric(
            "Face Visibility",
            f"{video_report['face_visibility']}%"
        )

        v2.metric(
            "Centered Framing",
            f"{video_report['centered_framing']}%"
        )

        st.caption(
            "Face visibility and framing are basic camera observations. "
            "They do not determine eye contact, confidence or stress."
        )

    with coach_col:

        st.markdown("### 🤖 AI Interviewer")

        st.markdown(
            '<div class="chat-bubble">'
            '<b>Interviewer</b><br>'
            + question +
            '</div>',
            unsafe_allow_html=True
        )

        try:

            question_audio = generate_speech(question)

            st.audio(
                question_audio,
                format="audio/mp3",
                autoplay=True
            )

            st.caption(
                "Listen to the spoken interview question."
            )

        except Exception as error:

            st.warning(
                f"Question audio unavailable: {error}"
            )

        st.divider()

        st.markdown("### 🎙️ Record Your Answer")

        st.caption(
            "Press Start Recording, speak your answer, "
            "then press Stop Recording."
        )

        audio_result = mic_recorder(
            start_prompt="🎙️ Start Recording",
            stop_prompt="⏹️ Stop Recording",
            just_once=True,
            use_container_width=True,
            key=f"mic_{index}"
        )

        transcript_key = f"transcript_{index}"

        if transcript_key not in st.session_state:
            st.session_state[transcript_key] = ""

        if audio_result:

            audio_id = audio_result.get("id")

            if audio_id != st.session_state.last_audio_id:

                st.session_state.last_audio_id = audio_id

                audio_bytes = audio_result.get("bytes")

                if audio_bytes:

                    st.session_state.answer_audio_duration = (
                        get_audio_duration(audio_bytes)
                    )

                    with st.spinner(
                        "Converting your speech into text..."
                    ):

                        try:

                            transcript = transcribe_audio(
                                audio_bytes,
                                language="en-IN"
                            )

                            st.session_state[transcript_key] = transcript

                            st.success(
                                "Voice successfully transcribed!"
                            )

                        except Exception as error:

                            st.error(str(error))

        st.text_area(
            "Your answer transcript",
            key=transcript_key,
            height=120,
            placeholder="Your recorded answer will appear here. You can edit it."
        )

        st.caption(
            "Speech recognition requires an internet connection. "
            "Review the transcript before evaluation."
        )

        if st.button(
            "✦ Evaluate My Answer",
            type="primary",
            use_container_width=True
        ):

            answer = st.session_state[transcript_key].strip()

            if not answer:

                st.warning(
                    "Record an answer or enter your transcript first."
                )

            else:

                with st.spinner(
                    "Gemini is evaluating your answer..."
                ):

                    try:

                        result = evaluate_answer(
                            question,
                            answer,
                            st.session_state.role
                        )

                        speech_metrics = analyze_speech(
                            answer,
                            st.session_state.answer_audio_duration
                        )

                        result["speech_metrics"] = speech_metrics

                        st.session_state.current_result = result
                        st.session_state.results.append(result)
                        st.session_state.speech_metrics = speech_metrics

                        st.rerun()

                    except Exception as error:

                        st.error(str(error))

    # -----------------------------------------------------
    # FEEDBACK SECTION
    # -----------------------------------------------------

    if st.session_state.current_result:

        result = st.session_state.current_result

        st.divider()

        st.subheader("📊 AI Evaluation")

        if result["verdict"] == "Correct":

            st.markdown(
                '<div class="feedback-good">'
                '<b>✓ Correct Answer</b>'
                '</div>',
                unsafe_allow_html=True
            )

        elif result["verdict"] == "Incorrect":

            st.markdown(
                '<div class="feedback-bad">'
                '<b>✕ Incorrect Answer</b>'
                '</div>',
                unsafe_allow_html=True
            )

        else:

            st.markdown(
                '<div class="feedback-neutral">'
                '<b>◐ Partially Correct</b>'
                '</div>',
                unsafe_allow_html=True
            )

        st.metric(
            "Technical Score",
            f"{result['score']}/10"
        )

        st.write("**AI Feedback**")
        st.write(result["feedback"])

        st.write("**What you did well**")

        for item in result["strengths"]:
            st.write(f"✓ {item}")

        st.write("**What to improve**")

        for item in result["improvements"]:
            st.write(f"• {item}")

        st.write("**Suggested answer**")
        st.info(result["sample_answer"])

        st.markdown("### 🎙️ Voice Coach")

        st.write(result["coach_message"])

        try:

            feedback_audio = generate_speech(
                result["coach_message"]
            )

            st.audio(
                feedback_audio,
                format="audio/mp3"
            )

        except Exception:
            st.caption(
                "Voice feedback could not be generated. "
                "Read the written feedback above."
            )

        speech_metrics = result.get("speech_metrics", {})

        st.markdown("### 🗣️ Communication Observations")

        m1, m2, m3 = st.columns(3)

        m1.metric(
            "Words",
            speech_metrics.get("word_count", 0)
        )

        m2.metric(
            "Words / Minute",
            speech_metrics.get("words_per_minute", 0)
        )

        m3.metric(
            "Filler Words",
            speech_metrics.get("filler_count", 0)
        )

        st.write(
            speech_metrics.get("pace_feedback", "")
        )

        st.write(
            speech_metrics.get("filler_feedback", "")
        )

        if st.button(
            "Next Interview Question ➜",
            type="primary",
            use_container_width=True
        ):

            st.session_state.question_index += 1
            st.session_state.current_result = None
            st.session_state.last_audio_id = None
            st.session_state.answer_audio_duration = 0.0
            st.session_state.speech_metrics = None

            st.rerun()


# =========================================================
# OPEN MODAL WHEN MOCK INTERVIEW STARTS
# =========================================================

if st.session_state.show_interview_dialog:

    interview_dialog()
    st.stop()


# =========================================================
# DASHBOARD
# =========================================================

if st.session_state.page == "Dashboard":

    hero_left, hero_right = st.columns(
        [1.05, 0.95],
        gap="large"
    )

    with hero_left:

        st.markdown("""
        <div class="hero">

            <div class="eyebrow">
                ✦ AI-POWERED INTERVIEW PREPARATION
            </div>

            <h1>
                Ace Your Next<br>
                Interview with<br>
                <span>Confidence.</span>
            </h1>

            <p>
                Practice smarter, improve your answers,
                and get AI-powered feedback to become
                interview-ready.
            </p>

        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "🚀 Start Practicing",
            type="primary",
            use_container_width=True
        ):

            st.session_state.show_setup = True
            st.rerun()

    with hero_right:

        st.markdown("""
        <div class="preview-panel">
            <div class="preview-inner">

                <div style="color:#2168d5;font-weight:800;">
                    🎙️ AI INTERVIEW PRACTICE
                </div>

                <br>

                <div class="preview-question">
                    Tell me about yourself and
                    your technical experience.
                </div>

                <div class="wave">
                    ▁ ▃ ▅ ▇ ▅ ▃ ▆ ▄ ▂
                </div>

                <hr>

                <div style="display:flex;justify-content:space-between;">
                    <b>✦ AI Feedback</b>
                    <b>✓ Answer Analysis</b>
                </div>

                <br>

                <div style="display:flex;justify-content:space-between;">
                    <b>📊 Performance</b>
                    <b>Personalized Insights</b>
                </div>

            </div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("## Everything You Need to Prepare")

    st.markdown(
        '<p class="muted">'
        'Build your skills with intelligent interview preparation.'
        '</p>',
        unsafe_allow_html=True
    )

    card1, card2, card3 = st.columns(3)

    with card1:

        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">📚</div>
            <h3>Daily Practice</h3>
            <p>
                Practice technical questions and improve
                your knowledge every day.
            </p>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "Open Daily Practice",
            key="daily_card",
            use_container_width=True
        ):

            st.session_state.page = "Daily Practice"
            st.rerun()

    with card2:

        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">🎥</div>
            <h3>AI Mock Interview</h3>
            <p>
                Experience webcam interviews with
                spoken questions and voice answers.
            </p>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "Open AI Mock Interview",
            key="mock_card",
            use_container_width=True
        ):

            st.session_state.page = "AI Mock Interview"
            st.rerun()

    with card3:

        st.markdown("""
        <div class="feature-card">
            <div class="feature-icon">🤖</div>
            <h3>AI Answer Evaluation</h3>
            <p>
                Get technical feedback, scores,
                strengths and suggestions.
            </p>
        </div>
        """, unsafe_allow_html=True)

        if st.button(
            "Open AI Evaluation",
            key="evaluation_card",
            use_container_width=True
        ):

            st.session_state.page = "Daily Practice"
            st.session_state.evaluation_only = True
            st.rerun()

    st.markdown("""
    <div class="footer">
        © InterviewAce · Practise Before the Real Interview
    </div>
    """, unsafe_allow_html=True)


    # -----------------------------------------------------
    # SETUP
    # -----------------------------------------------------

    if st.session_state.show_setup:

        st.divider()

        st.subheader("🚀 Configure Your Practice")

        mode = st.radio(
            "Select your practice mode",
            ["Daily Practice", "AI Mock Interview"],
            horizontal=True
        )

        role = st.selectbox(
            "Choose your role",
            get_roles()
        )

        difficulty = "Mixed"
        count = 5

        if mode == "Daily Practice":

            difficulty = st.selectbox(
                "Difficulty",
                ["Easy", "Medium", "Hard"]
            )

            count = st.selectbox(
                "Number of questions",
                [5, 10, 15]
            )

        else:

            st.info(
                "Your camera will open in a centered interview window. "
                "The AI will ask spoken questions and evaluate your answers."
            )

        if st.button(
            "Start Now",
            type="primary",
            use_container_width=True
        ):

            start_session(
                mode,
                role,
                difficulty,
                count
            )

            st.session_state.show_setup = False

            st.rerun()


# =========================================================
# DAILY PRACTICE
# =========================================================

elif st.session_state.page == "Daily Practice":

    st.title("📚 Daily Practice")

    if not st.session_state.questions or (
        st.session_state.mode != "Daily Practice"
    ):

        role = st.selectbox(
            "Select your role",
            get_roles(),
            key="daily_role"
        )

        difficulty = st.selectbox(
            "Select difficulty",
            ["Easy", "Medium", "Hard"],
            key="daily_difficulty"
        )

        count = st.selectbox(
            "Number of questions",
            [5, 10, 15],
            key="daily_count"
        )

        if st.button(
            "Start Daily Practice",
            type="primary",
            use_container_width=True
        ):

            start_session(
                "Daily Practice",
                role,
                difficulty,
                count
            )

            st.rerun()

    elif st.session_state.question_index < len(
        st.session_state.questions
    ):

        index = st.session_state.question_index

        question = st.session_state.questions[index]

        st.progress(
            (index + 1) / len(st.session_state.questions)
        )

        st.caption(
            f"Question {index + 1} of "
            f"{len(st.session_state.questions)}"
        )

        st.markdown(
            f'<div class="panel"><h3>{question}</h3></div>',
            unsafe_allow_html=True
        )

        answer_key = f"daily_answer_{index}"

        if answer_key not in st.session_state:
            st.session_state[answer_key] = ""

        st.text_area(
            "Your answer",
            key=answer_key,
            height=180
        )

        if st.session_state.current_result is None:

            if st.button(
                "Evaluate with Gemini",
                type="primary",
                use_container_width=True
            ):

                answer = st.session_state[answer_key].strip()

                if not answer:
                    st.warning("Please enter your answer.")
                else:

                    with st.spinner("Evaluating your answer..."):

                        try:

                            result = evaluate_answer(
                                question,
                                answer,
                                st.session_state.role
                            )

                            st.session_state.current_result = result
                            st.session_state.results.append(result)

                            st.rerun()

                        except Exception as error:
                            st.error(str(error))

        else:

            result = st.session_state.current_result

            st.metric(
                "Score",
                f"{result['score']}/10"
            )

            st.write(
                f"**Verdict:** {result['verdict']}"
            )

            st.write(result["feedback"])

            st.subheader("Improved Answer")
            st.info(result["sample_answer"])

            if st.button(
                "Next Question",
                type="primary",
                use_container_width=True
            ):

                st.session_state.question_index += 1
                st.session_state.current_result = None

                st.rerun()

    else:

        st.success("Daily practice completed!")

        if st.session_state.results:

            total = sum(
                item["score"]
                for item in st.session_state.results
            )

            st.metric(
                "Average Score",
                f"{total / len(st.session_state.results):.1f}/10"
            )

        if st.button("Start New Practice"):
            st.session_state.questions = []
            st.session_state.results = []
            st.session_state.question_index = 0
            st.session_state.current_result = None
            st.rerun()


# =========================================================
# AI MOCK INTERVIEW SETUP
# =========================================================

elif st.session_state.page == "AI Mock Interview":

    st.title("🎥 AI Mock Interview")

    st.markdown("""
    <div class="panel">

        <h3>Practice in a realistic interview environment</h3>

        <p class="muted">
            Your AI interviewer asks questions aloud.
            Answer using your microphone, receive technical
            feedback and review your communication observations.
        </p>

        <p>
            🎥 Live webcam
            &nbsp;&nbsp; 🎙️ Voice answers
            &nbsp;&nbsp; 🤖 Gemini evaluation
            &nbsp;&nbsp; 📊 Final report
        </p>

    </div>
    """, unsafe_allow_html=True)

    st.write("")

    role = st.selectbox(
        "Select your interview role",
        get_roles(),
        key="mock_role_setup"
    )

    st.info(
        "Camera observations cover face visibility, framing and lighting. "
        "The system does not claim to detect emotions or stress."
    )

    if st.button(
        "🎬 Start Video Interview",
        type="primary",
        use_container_width=True
    ):

        start_session(
            "AI Mock Interview",
            role
        )

        st.rerun()


# =========================================================
# INSIGHTS
# =========================================================

elif st.session_state.page == "Insights":

    st.title("📊 Interview Insights")

    results = st.session_state.results

    if not results:

        st.info(
            "Complete a practice session to see your performance insights."
        )

    else:

        total_score = sum(
            result["score"] for result in results
        )

        average = total_score / len(results)

        a, b, c = st.columns(3)

        a.metric(
            "Average Technical Score",
            f"{average:.1f}/10"
        )

        b.metric(
            "Questions Completed",
            len(results)
        )

        c.metric(
            "Highest Score",
            f"{max(r['score'] for r in results):.1f}/10"
        )

        st.divider()

        st.subheader("Question-wise Performance")

        for number, result in enumerate(results, 1):

            with st.expander(
                f"Question {number} · {result['score']}/10"
            ):

                st.write(
                    f"**Verdict:** {result['verdict']}"
                )

                st.write(result["feedback"])

                for item in result["improvements"]:
                    st.write(f"• {item}")

        if st.session_state.mode == "AI Mock Interview":

            report = get_video_report()

            st.subheader("Camera Observations")

            x, y = st.columns(2)

            x.metric(
                "Face Visibility",
                f"{report['face_visibility']}%"
            )

            y.metric(
                "Centered Framing",
                f"{report['centered_framing']}%"
            )

            st.caption(
                "These observations are not eye-contact or confidence scores."
            )
