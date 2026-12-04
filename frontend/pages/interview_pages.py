import html

import streamlit as st
from streamlit_mic_recorder import mic_recorder
from streamlit_webrtc import webrtc_streamer

from backend import (
    ai_evaluator,
    questions as question_bank,
    resume_parser,
    speech,
    video_observer,
    voice_interviewer,
)
from frontend import state


@st.cache_data(show_spinner=False)
def _cached_tts(text: str) -> bytes:
    return voice_interviewer.generate_question_audio(text)


def _render_tts_audio(text: str, autoplay: bool = False) -> None:
    user = st.session_state.get("user") or {}
    if not user.get("tts_enabled", 1):
        return
    try:
        audio_bytes = _cached_tts(text)
        st.audio(audio_bytes, format="audio/mp3", autoplay=autoplay)
    except Exception as error:
        st.caption(f"Spoken audio unavailable: {error}")


def _render_evaluation_panel(result: dict, current_question: str, allow_followup: bool = True) -> None:
    """Shared evaluation + communication analytics + follow-up UI across all interview modes."""
    st.divider()
    st.subheader("📊 AI Evaluation")

    verdict = result.get("verdict", "Partially Correct")
    if verdict == "Correct":
        st.markdown('<div class="feedback-good"><b>✓ Correct Answer</b></div>', unsafe_allow_html=True)
    elif verdict == "Incorrect":
        st.markdown('<div class="feedback-bad"><b>✕ Incorrect Answer</b></div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="feedback-neutral"><b>◐ Partially Correct</b></div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    c1.metric("Technical Score", f"{result['score']}/10")
    c2.metric("Rating", result.get("rating", "Fair"))

    st.write("**Detailed Feedback**")
    st.write(result.get("feedback", ""))

    col_s, col_w, col_i = st.columns(3)
    with col_s:
        st.write("**Strengths**")
        for item in result.get("strengths", []) or ["None noted"]:
            st.write(f"✓ {item}")
    with col_w:
        st.write("**Weaknesses**")
        for item in result.get("weaknesses", []) or ["None noted"]:
            st.write(f"• {item}")
    with col_i:
        st.write("**Improvements**")
        for item in result.get("improvements", []) or ["Keep practicing"]:
            st.write(f"→ {item}")

    st.write("**Ideal Sample Answer**")
    st.info(result.get("sample_answer", ""))

    if result.get("coach_message"):
        st.markdown("### 🎙️ Voice Coach")
        st.write(result["coach_message"])
        _render_tts_audio(result["coach_message"], autoplay=False)

    comm = result.get("speech_metrics") or {}
    if comm:
        st.markdown("### 🗣️ Communication Analytics")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Comm Score", f"{comm.get('communication_score', 0):.1f}/10")
        m2.metric("Word Count", comm.get("word_count", 0))
        m3.metric(
            "Speaking Pace",
            f"{comm['words_per_minute']} WPM" if comm.get("wpm_measured") else "N/A (Text)",
        )
        m4.metric("Filler / Repeats", f"{comm.get('filler_count', 0)} / {comm.get('repeated_words_count', 0)}")

        st.caption(
            f"Completeness: {comm.get('completeness_label', 'N/A')} · "
            f"Vocabulary Diversity: {comm.get('vocabulary_diversity', 0)} · "
            f"{comm.get('pace_feedback', '')} {comm.get('filler_feedback', '')}"
        )
        if not comm.get("long_pauses_available"):
            st.caption("Pause timing was not measured (requires segment timestamps).")

    # Follow-up question option
    if (
        allow_followup
        and not st.session_state.get("followup_used")
        and st.session_state.get("followup_question") is None
    ):
        if st.button("💬 Ask AI Follow-Up Question", use_container_width=True):
            with st.spinner("Generating follow-up question..."):
                try:
                    fq = ai_evaluator.generate_followup_question(
                        question=current_question,
                        answer=result.get("candidate_answer", ""),
                        role=st.session_state.role,
                        difficulty=st.session_state.difficulty,
                        mode=st.session_state.mode,
                        experience_level=(st.session_state.get("user") or {}).get(
                            "experience_level", st.session_state.difficulty
                        ),
                        candidate_skills=st.session_state.get("candidate_skills", ""),
                        resume_text=st.session_state.get("resume_text", ""),
                        job_description=st.session_state.get("job_description", ""),
                        previous_questions=(
                            list(st.session_state.get("questions", []))
                            + [
                                item.get("question", "")
                                for item in st.session_state.get("results", [])
                            ]
                        ),
                        previous_answers=[
                            item.get("candidate_answer", "")
                            for item in st.session_state.get("results", [])
                        ],
                    )
                    st.session_state.followup_question = fq
                    st.session_state.followup_used = True
                    st.session_state.current_result = None
                    st.rerun()
                except Exception as error:
                    st.error(str(error))


def _render_voice_recorder_block(widget_key: str, transcript_key: str) -> tuple[str, float]:
    """Shared real microphone recording, playback, and SpeechRecognition transcription block."""
    user = st.session_state.get("user") or {}
    lang = user.get("voice_language", "en-IN")

    st.caption("Click Start Recording, speak your answer, then click Stop Recording.")
    audio_result = mic_recorder(
        start_prompt="🎙️ Start Recording",
        stop_prompt="⏹️ Stop Recording",
        just_once=True,
        use_container_width=True,
        key=f"mic_{widget_key}",
    )

    if transcript_key not in st.session_state:
        st.session_state[transcript_key] = ""

    if audio_result:
        audio_id = audio_result.get("id")
        if audio_id != st.session_state.last_audio_id:
            st.session_state.last_audio_id = audio_id
            audio_bytes = audio_result.get("bytes")
            if audio_bytes:
                st.session_state.last_audio_bytes = audio_bytes
                st.session_state.answer_audio_duration = speech.get_audio_duration(audio_bytes)
                with st.spinner("Transcribing your recording..."):
                    try:
                        transcript = speech.transcribe_audio(audio_bytes, language=lang)
                        st.session_state[transcript_key] = transcript
                        st.success("Voice transcribed! Review or edit below before submitting.")
                    except Exception as error:
                        st.error(str(error))

    if st.session_state.get("last_audio_bytes"):
        st.caption(
            f"Recorded audio playback (duration: {st.session_state.answer_audio_duration:.1f}s)"
        )
        st.audio(st.session_state.last_audio_bytes)

    transcript_text = st.text_area(
        "Your Answer Transcript",
        key=transcript_key,
        height=130,
        placeholder="Your transcribed answer appears here. You can review or edit it.",
    )
    return transcript_text, float(st.session_state.get("answer_audio_duration") or 0.0)


def _render_setup_panel(mode: str, allow_resume_jd: bool = False) -> None:
    """Shared interview configuration UI for Daily, Mock, Voice, and Video modes."""
    user = st.session_state.get("user") or {}
    roles = question_bank.get_roles()
    diffs = question_bank.get_difficulties()

    default_role = user.get("target_role", "Python Developer")
    default_diff = user.get("preferred_difficulty", "Intermediate")
    default_count = max(5, min(10, int(user.get("preferred_question_count", 5))))

    st.markdown('<div class="panel">', unsafe_allow_html=True)
    col1, col2, col3 = st.columns(3)
    with col1:
        role = st.selectbox(
            "Interview Role",
            roles,
            index=roles.index(default_role) if default_role in roles else 0,
            key=f"{mode}_role",
        )
    with col2:
        difficulty = st.selectbox(
            "Difficulty Level",
            diffs,
            index=diffs.index(default_diff) if default_diff in diffs else 1,
            key=f"{mode}_diff",
        )
    with col3:
        count = st.slider(
            "Number of Questions",
            min_value=5,
            max_value=10,
            value=default_count,
            key=f"{mode}_count",
        )

    use_ai = st.checkbox(
        "Generate dynamic questions with Gemini AI (falls back to curated bank if offline)",
        value=True,
        key=f"{mode}_use_ai",
    )
    candidate_skills = st.text_input(
        "Key Skills (Optional)",
        key=f"{mode}_candidate_skills",
        placeholder="e.g., Python, REST APIs, SQL, debugging",
    )

    resume_text = ""
    job_description = ""
    if allow_resume_jd:
        with st.expander("Optional: Tailor Questions to Your Resume & Job Description"):
            uploaded_resume = st.file_uploader(
                "Upload Resume (PDF or TXT)",
                type=["pdf", "txt"],
                key=f"{mode}_resume_file",
            )
            if uploaded_resume is not None:
                try:
                    resume_text = resume_parser.extract_text_from_upload(
                        uploaded_resume.getvalue(),
                        uploaded_resume.name,
                    )
                    st.success(f"Extracted {len(resume_text)} characters from {uploaded_resume.name}.")
                except Exception as error:
                    st.error(str(error))
            job_description = st.text_area(
                "Paste Target Job Description (Optional)",
                height=110,
                key=f"{mode}_jd_text",
                placeholder="Paste key responsibilities or required skills...",
            )

    if st.button(f"🚀 Start {mode}", type="primary", use_container_width=True, key=f"start_{mode}"):
        with st.spinner("Preparing your interview session..."):
            try:
                state.start_interview_session(
                    mode=mode,
                    role=role,
                    difficulty=difficulty,
                    count=count,
                    resume_text=resume_text,
                    job_description=job_description,
                    use_ai=use_ai,
                    candidate_skills=candidate_skills,
                )
                st.rerun()
            except Exception as error:
                st.error(f"Could not start session: {error}")
    st.markdown("</div>", unsafe_allow_html=True)


def _render_active_interview_flow(mode: str, allow_voice: bool = True, allow_text: bool = True) -> None:
    """Shared progression loop for Daily Practice, Mock Interview, and Voice Interview."""
    if st.session_state.get("question_source") == "question_bank_fallback":
        st.warning(
            st.session_state.get("question_warning")
            or "Gemini could not provide a valid question set. Curated role questions are being used."
        )

    questions = st.session_state.questions
    index = st.session_state.question_index

    if index >= len(questions):
        st.success(f"🎉 {mode} completed!")
        if st.button("Save & View Full Interview Results", type="primary", use_container_width=True):
            with st.spinner("Finalizing scores and generating summary..."):
                state.finalize_interview_session()
                st.session_state.page = "Interview Results"
                st.rerun()
        return

    is_followup = st.session_state.get("followup_question") is not None
    current_question = (
        st.session_state.followup_question if is_followup else questions[index]
    )

    st.progress((index + 1) / len(questions))
    st.caption(
        f"{st.session_state.role} · {st.session_state.difficulty} · "
        + ("Follow-Up Question" if is_followup else f"Question {index + 1} of {len(questions)}")
    )

    st.markdown(
        f'<div class="chat-bubble"><b>AI Interviewer</b><br>{html.escape(current_question)}</div>',
        unsafe_allow_html=True,
    )

    if mode == "Voice Interview":
        _render_tts_audio(current_question, autoplay=True)
    elif allow_voice:
        _render_tts_audio(current_question, autoplay=False)

    widget_id = f"{mode}_{index}_{'fu' if is_followup else 'main'}"
    transcript_key = f"ans_{widget_id}"

    answer_mode = "text"
    audio_duration = 0.0

    if st.session_state.current_result is None:
        if allow_voice and allow_text:
            input_choice = st.radio(
                "Answer Input Method",
                ["Type Answer", "Speak Answer (Microphone)"],
                horizontal=True,
                key=f"input_method_{widget_id}",
            )
        elif allow_voice:
            input_choice = "Speak Answer (Microphone)"
        else:
            input_choice = "Type Answer"

        if input_choice == "Speak Answer (Microphone)":
            answer_mode = "voice"
            answer_text, audio_duration = _render_voice_recorder_block(widget_id, transcript_key)
        else:
            if transcript_key not in st.session_state:
                st.session_state[transcript_key] = ""
            answer_text = st.text_area(
                "Your Answer",
                key=transcript_key,
                height=160,
                placeholder="Write a clear, structured technical explanation...",
            )

        col_eval, col_cancel = st.columns([3, 1])
        with col_eval:
            if st.button("✦ Submit & Evaluate Answer", type="primary", use_container_width=True):
                cleaned = (answer_text or "").strip()
                if not cleaned:
                    st.warning("Please provide or record an answer before evaluating.")
                else:
                    with st.spinner("Evaluating your answer with Gemini..."):
                        try:
                            state.submit_and_evaluate_answer(
                                question=current_question,
                                answer=cleaned,
                                answer_mode=answer_mode,
                                audio_duration_seconds=audio_duration,
                                is_followup=is_followup,
                            )
                            st.rerun()
                        except Exception as error:
                            st.error(str(error))
        with col_cancel:
            if st.button("End Early", use_container_width=True):
                if st.session_state.results:
                    state.finalize_interview_session()
                    st.session_state.page = "Interview Results"
                else:
                    state.reset_active_interview_state()
                st.rerun()
    else:
        _render_evaluation_panel(
            st.session_state.current_result,
            current_question,
            allow_followup=(mode in ("Mock Interview", "Voice Interview") and not is_followup),
        )

        next_label = (
            "Continue to Next Question ➜"
            if index + 1 < len(questions)
            else "Finish & View Results ➜"
        )
        if st.button(next_label, type="primary", use_container_width=True):
            if is_followup:
                st.session_state.followup_question = None
            st.session_state.followup_used = False
            st.session_state.question_index += 1
            st.session_state.current_result = None
            st.session_state.last_audio_id = None
            st.session_state.last_audio_bytes = None
            st.session_state.answer_audio_duration = 0.0
            st.session_state.speech_metrics = None
            st.rerun()


def render_daily_practice_page() -> None:
    st.title("📚 Daily Practice")
    st.caption("Focused technical question drills with instant Gemini feedback and saved history.")

    if not st.session_state.interview_started or st.session_state.mode != "Daily Practice":
        _render_setup_panel("Daily Practice", allow_resume_jd=False)
    else:
        _render_active_interview_flow("Daily Practice", allow_voice=False, allow_text=True)


def render_mock_interview_page() -> None:
    st.title("🤖 Mock Interview")
    st.caption("Full technical mock interview with Resume/JD tailoring, follow-up questions, and text or voice answers.")

    if not st.session_state.interview_started or st.session_state.mode != "Mock Interview":
        _render_setup_panel("Mock Interview", allow_resume_jd=True)
    else:
        _render_active_interview_flow("Mock Interview", allow_voice=True, allow_text=True)


def render_voice_interview_page() -> None:
    st.title("🎙️ Voice Interview")
    st.caption("Hands-on spoken interview: hear AI questions, record voice answers, and review speech analytics.")

    if not st.session_state.interview_started or st.session_state.mode != "Voice Interview":
        _render_setup_panel("Voice Interview", allow_resume_jd=True)
    else:
        _render_active_interview_flow("Voice Interview", allow_voice=True, allow_text=False)


def _render_video_metrics(report: dict) -> None:
    """Render aggregate session framing metrics without implying live validity."""
    if not report.get("metrics_available"):
        return

    st.markdown("**Session framing summary**")
    v1, v2, v3 = st.columns(3)
    v1.metric("Face Visibility", f"{report['face_visibility']}%")
    v2.metric("Centered Framing", f"{report['centered_framing']}%")
    v3.metric("Face Position & Size", f"{report['face_position_size']}%")

    caption = f"Frames analyzed: {report.get('frames_analyzed', 0)}"
    if report.get("invalid_frames"):
        caption += f" · Unprocessed frames: {report['invalid_frames']}"
    st.caption(caption + f" · Lighting: {report.get('brightness', 0)}/255")


def _render_video_feedback(report: dict, live: bool) -> None:
    """Render current or summary-only visual setup feedback."""
    if not report.get("metrics_available"):
        if report.get("face_detection_available") is False:
            st.warning(
                "Face and framing detection are unavailable. Camera preview may still work, "
                "but framing metrics are not being measured or scored."
            )
            if report.get("face_detection_error"):
                st.caption(f"Detector detail: {report['face_detection_error']}")
        elif report.get("live_framing_status") == "invalid":
            st.warning(
                report.get("live_framing_message")
                or "The latest camera frame could not be processed. Check the camera stream or restart the camera."
            )
        elif report.get("invalid_frames"):
            st.warning(
                "Camera frames are arriving but could not be processed. "
                "Try restarting the camera or checking browser permissions."
            )
        else:
            st.info("Waiting for camera frames to analyze visual framing...")
        return

    if not live:
        st.caption("Camera is stopped. Showing this session's framing summary.")
        _render_video_metrics(report)
        return

    if report.get("is_stale"):
        st.warning(
            "Live framing status is stale — no processed camera frames have arrived recently. "
            "Check browser/camera permissions or restart the camera."
        )
        _render_video_metrics(report)
        return

    if report.get("live_framing_status") == "invalid":
        st.warning(
            report.get("live_framing_message")
            or "The latest camera frame could not be processed."
        )
        _render_video_metrics(report)
        return

    if not report.get("live_status_available"):
        st.info("Live framing status is unavailable for this session.")
        _render_video_metrics(report)
        return

    if report.get("live_face_visible"):
        st.success("✅ Face visible")
    else:
        st.warning("⚠️ Face not detected — move into the camera frame.")

    framing_col, posture_col = st.columns(2)
    with framing_col:
        st.markdown("**Framing**")
        st.write(report.get("live_framing_message") or "Framing estimate unavailable.")
    with posture_col:
        st.markdown("**Face position & size**")
        st.write(report.get("live_posture_message") or "Approximate face position and size estimate unavailable.")

    if report.get("camera_facing_available"):
        facing = report.get("live_camera_facing")
        if facing is True:
            st.success("✅ Camera-facing estimate: likely facing the camera")
        elif facing is False:
            st.warning("↔️ Camera-facing estimate: turn more toward the camera")
        else:
            st.info("Camera-facing estimate unavailable for this frame.")
        if report.get("live_camera_facing_message"):
            st.caption(report["live_camera_facing_message"])
    else:
        st.info("Camera-facing estimate is unavailable on this system.")
        if report.get("camera_facing_error"):
            st.caption(f"Estimate detail: {report['camera_facing_error']}")

    st.caption(
        "Camera-facing is a rough eye-position estimate only — not eye-contact detection. "
        "No emotion or personality inference."
    )
    _render_video_metrics(report)


@st.fragment(run_every=0.75)
def _render_video_live_feedback() -> None:
    """Poll thread-safe camera observations so live status stays current."""
    report = video_observer.get_video_report(
        st.session_state.video_stats,
        st.session_state.video_lock,
    )
    _render_video_feedback(report, live=True)


def render_video_interview_page() -> None:
    st.title("🎥 Video Interview")
    st.caption(
        "Practice on camera with spoken questions, voice answers, and opt-in framing observations."
    )

    if not st.session_state.interview_started or st.session_state.mode != "Video Interview":
        st.info(
            "Privacy Notice: Camera access requires your explicit permission. "
            "Camera frames are streamed to the server running InterviewAce and processed there frame-by-frame only for face visibility, camera framing, "
            "approximate face-box position and size, lighting, and a rough camera-facing estimate based on "
            "visible eye regions. Raw frames are not written to the application database; aggregate observations are saved with the interview result. InterviewAce never secretly records, "
            "people, detects eye contact, or infers emotions, personality, intelligence, or honesty."
        )
        consent = st.checkbox(
            "I grant permission for my webcam frames to be sent to the InterviewAce server for framing observations during this interview.",
            value=st.session_state.get("camera_permission_granted", False),
            key="video_consent_checkbox",
        )
        st.session_state.camera_permission_granted = consent
        if not consent:
            st.warning("Please confirm webcam permission above before starting a Video Interview (or use Voice/Mock Interview instead).")
        else:
            _render_setup_panel("Video Interview", allow_resume_jd=True)
        return

    questions = st.session_state.questions
    index = st.session_state.question_index

    if st.session_state.get("question_source") == "question_bank_fallback":
        st.warning(
            st.session_state.get("question_warning")
            or "Gemini could not provide a valid question set. Curated role questions are being used."
        )

    if index >= len(questions):
        st.success("🎉 Video Interview completed!")
        if st.button("Save & View Full Interview Results", type="primary", use_container_width=True):
            with st.spinner("Saving video observations and finalizing results..."):
                state.finalize_interview_session()
                st.session_state.page = "Interview Results"
                st.rerun()
        return

    is_followup = st.session_state.get("followup_question") is not None
    current_question = st.session_state.followup_question if is_followup else questions[index]

    st.progress((index + 1) / len(questions))
    st.caption(f"{st.session_state.role} · {st.session_state.difficulty} · Question {index + 1} of {len(questions)}")

    cam_col, coach_col = st.columns([1.35, 1.15], gap="large")

    with cam_col:
        st.markdown("### 🎥 Live Camera")
        ctrl1, ctrl2 = st.columns(2)
        with ctrl1:
            if st.button(
                "⏹️ Stop Camera" if st.session_state.camera_active else "▶️ Start Camera",
                use_container_width=True,
            ):
                if st.session_state.camera_permission_granted:
                    st.session_state.camera_active = not st.session_state.camera_active
                    st.rerun()
                else:
                    st.error("Camera permission not granted.")
        with ctrl2:
            if st.button("End Interview Early", use_container_width=True):
                if st.session_state.results:
                    state.finalize_interview_session()
                    st.session_state.page = "Interview Results"
                else:
                    state.reset_active_interview_state()
                st.rerun()

        if st.session_state.camera_active and st.session_state.camera_permission_granted:
            st.markdown('<div class="video-panel">', unsafe_allow_html=True)
            video_ctx = webrtc_streamer(
                key="interview_camera_main",
                video_frame_callback=video_observer.create_video_callback(
                    st.session_state.video_stats,
                    st.session_state.video_lock,
                ),
                rtc_configuration={"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},
                media_stream_constraints={"video": True, "audio": False},
                desired_playing_state=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)
            if video_ctx.state.playing:
                st.success("Camera connected (live preview active)")
            else:
                st.info("Waiting for browser camera stream permission...")
            _render_video_live_feedback()
        else:
            st.info("Camera is currently stopped. Click 'Start Camera' when you are ready.")
            report = video_observer.get_video_report(
                st.session_state.video_stats,
                st.session_state.video_lock,
            )
            _render_video_feedback(report, live=False)

    with coach_col:
        st.markdown("### 🤖 AI Interviewer")
        st.markdown(
            f'<div class="chat-bubble"><b>Interviewer</b><br>{html.escape(current_question)}</div>',
            unsafe_allow_html=True,
        )
        _render_tts_audio(current_question, autoplay=True)

        widget_id = f"video_{index}_{'fu' if is_followup else 'main'}"
        transcript_key = f"ans_{widget_id}"

        if st.session_state.current_result is None:
            answer_text, audio_duration = _render_voice_recorder_block(widget_id, transcript_key)
            if st.button("✦ Evaluate My Answer", type="primary", use_container_width=True):
                cleaned = (answer_text or "").strip()
                if not cleaned:
                    st.warning("Please record or type your answer first.")
                else:
                    with st.spinner("Evaluating your answer..."):
                        try:
                            state.submit_and_evaluate_answer(
                                question=current_question,
                                answer=cleaned,
                                answer_mode="voice",
                                audio_duration_seconds=audio_duration,
                                is_followup=is_followup,
                            )
                            st.rerun()
                        except Exception as error:
                            st.error(str(error))
        else:
            _render_evaluation_panel(
                st.session_state.current_result,
                current_question,
                allow_followup=(not is_followup),
            )
            if st.button("Next Question ➜", type="primary", use_container_width=True):
                if is_followup:
                    st.session_state.followup_question = None
                st.session_state.followup_used = False
                st.session_state.question_index += 1
                st.session_state.current_result = None
                st.session_state.last_audio_id = None
                st.session_state.last_audio_bytes = None
                st.session_state.answer_audio_duration = 0.0
                st.session_state.speech_metrics = None
                st.rerun()
