import pandas as pd
import streamlit as st

from backend import database, pdf_report


def render_results_page() -> None:
    """Render the complete Interview Results page backed by saved SQLite data."""
    user = st.session_state.user
    st.title("📋 Interview Results")

    session_id = st.session_state.get("selected_result_session_id")
    if session_id is None:
        history = database.get_interview_history(limit=1, user_id=user["id"])
        if history:
            session_id = history[0]["id"]

    if session_id is None:
        st.info("No saved interview results yet. Complete a practice or mock interview to view your report.")
        if st.button("Go to Mock Interview", type="primary"):
            st.session_state.page = "Mock Interview"
            st.rerun()
        return

    details = database.get_interview_details(session_id, user_id=user["id"])
    if not details:
        st.warning("Could not find that interview session for your account.")
        return

    session = details["session"]
    answers = details["answers"]

    duration_sec = float(session.get("duration_seconds") or 0.0)
    mins = int(duration_sec // 60)
    secs = int(duration_sec % 60)
    duration_str = f"{mins}m {secs}s" if duration_sec > 0 else "N/A"
    comm_score = session.get("communication_score")

    st.caption(
        f"**{session['role']}** · {session.get('mode', 'Mock Interview')} · "
        f"{session.get('difficulty', 'Intermediate')} · Date: {session['started_at'][:19].replace('T', ' ')} UTC"
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Technical Score", f"{float(session.get('total_score') or 0):.1f}/10")
    m2.metric(
        "Communication Score",
        f"{float(comm_score):.1f}/10" if comm_score is not None else "N/A",
    )
    m3.metric("Questions Answered", len(answers))
    m4.metric("Duration", duration_str)

    if session.get("overall_feedback"):
        st.markdown("### 📝 Overall Feedback")
        st.info(session["overall_feedback"])

    candidate_name = user.get("full_name") or user.get("username")
    pdf_bytes = pdf_report.generate_interview_pdf(details, candidate_name=candidate_name)
    st.download_button(
        label="📄 Download PDF Interview Report",
        data=pdf_bytes,
        file_name=f"interviewace_report_{session['id']}.pdf",
        mime="application/pdf",
        type="primary",
        use_container_width=True,
    )

    video_obs = session.get("video_observations")
    if isinstance(video_obs, dict) and video_obs.get("frames_analyzed", 0) > 0:
        st.markdown("### 🎥 Camera Setup Observations")
        metrics_available = video_obs.get("metrics_available", True) and (
            video_obs.get("face_detection_available", True) is not False
        )
        if metrics_available:
            v1, v2, v3 = st.columns(3)
            v1.metric("Face Visibility", f"{video_obs.get('face_visibility', 0)}%")
            v2.metric("Centered Framing", f"{video_obs.get('centered_framing', 0)}%")
            v3.metric(
                "Face Position & Size",
                f"{video_obs.get('face_position_size', video_obs.get('posture_framing', 0))}%",
            )
        else:
            st.warning(
                "Face/framing metrics were unavailable for this session. "
                "No 0% framing score is shown because the detector was not available."
            )
        for obs in video_obs.get("observations", []):
            st.write(f"• {obs}")
        st.caption("Camera observations reflect framing/lighting only and never evaluate emotion or honesty.")

    if answers:
        st.markdown("### 📈 Question-Wise Scores")
        chart_df = pd.DataFrame(
            {
                "Question": [f"Q{idx}" for idx in range(1, len(answers) + 1)],
                "Technical Score": [float(a.get("score") or 0.0) for a in answers],
            }
        ).set_index("Question")
        st.bar_chart(
            chart_df,
            alt="Technical scores for each question in this interview.",
        )

        st.markdown("### 🔍 Detailed Question Breakdown")
        for idx, ans in enumerate(answers, start=1):
            score_val = float(ans.get("score") or 0.0)
            verdict = ans.get("verdict") or ans.get("rating") or "Evaluated"
            with st.expander(f"Question {idx} · {score_val:.1f}/10 ({verdict})"):
                st.write(f"**Question:** {ans['question']}")
                st.write(f"**Your Answer ({ans.get('answer_mode', 'text')}):** {ans.get('candidate_answer') or ''}")
                st.write(f"**AI Feedback:** {ans.get('feedback') or ''}")

                c1, c2, c3 = st.columns(3)
                with c1:
                    st.write("**Strengths**")
                    for item in ans.get("strengths") or ["None noted"]:
                        st.write(f"✓ {item}")
                with c2:
                    st.write("**Weaknesses**")
                    for item in ans.get("weaknesses") or ["None noted"]:
                        st.write(f"• {item}")
                with c3:
                    st.write("**Improvements**")
                    for item in ans.get("improvements") or ["None noted"]:
                        st.write(f"→ {item}")

                if ans.get("sample_answer"):
                    st.info(f"**Ideal Sample Answer:** {ans['sample_answer']}")

                sm = ans.get("speech_metrics")
                if isinstance(sm, dict):
                    st.caption(
                        f"Communication Score: {sm.get('communication_score', 0)}/10 · "
                        f"Words: {sm.get('word_count', 0)} · "
                        f"WPM: {sm['words_per_minute'] if sm.get('wpm_measured') else 'N/A'} · "
                        f"Fillers: {sm.get('filler_count', 0)} · "
                        f"Repeats: {sm.get('repeated_words_count', 0)}"
                    )


def render_history_page() -> None:
    """Render user-scoped Interview History."""
    user = st.session_state.user
    st.title("🗂️ Interview History")

    sessions = database.get_interview_history(limit=100, user_id=user["id"])
    if not sessions:
        st.info("You have no saved interviews yet. Complete an interview to build your history.")
        return

    roles = ["All Roles"] + sorted({s["role"] for s in sessions})
    modes = ["All Modes"] + sorted({s.get("mode", "Mock Interview") for s in sessions})
    f1, f2 = st.columns(2)
    role_filter = f1.selectbox("Filter by Role", roles)
    mode_filter = f2.selectbox("Filter by Mode", modes)

    filtered = [
        s for s in sessions
        if (role_filter == "All Roles" or s["role"] == role_filter)
        and (mode_filter == "All Modes" or s.get("mode", "Mock Interview") == mode_filter)
    ]

    if not filtered:
        st.warning("No interview sessions match your selected filters.")
        return

    candidate_name = user.get("full_name") or user.get("username")
    for sess in filtered:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        c1, c2, c3, c4, c5 = st.columns([2.3, 1.1, 1.1, 1.1, 0.9])
        c1.write(
            f"**{sess['role']}** · {sess.get('mode', 'Mock Interview')} ({sess.get('difficulty', 'Intermediate')})\n\n"
            f"Date: {sess['started_at'][:19].replace('T', ' ')} UTC · Status: {sess['status']}"
        )
        c2.metric("Tech Score", f"{float(sess.get('total_score') or 0):.1f}/10")
        c3.metric("Answers", sess.get("answered_count", 0))

        with c4:
            if st.button("View Results", key=f"hist_view_{sess['id']}", use_container_width=True):
                st.session_state.selected_result_session_id = sess["id"]
                st.session_state.page = "Interview Results"
                st.rerun()
            details = database.get_interview_details(sess["id"], user_id=user["id"])
            if details:
                pdf_bytes = pdf_report.generate_interview_pdf(details, candidate_name=candidate_name)
                st.download_button(
                    "PDF",
                    data=pdf_bytes,
                    file_name=f"interviewace_report_{sess['id']}.pdf",
                    mime="application/pdf",
                    key=f"hist_pdf_{sess['id']}",
                    use_container_width=True,
                )
        with c5:
            if st.button("Delete", key=f"hist_del_{sess['id']}", use_container_width=True):
                database.delete_interview_session(sess["id"], user["id"])
                if st.session_state.get("selected_result_session_id") == sess["id"]:
                    st.session_state.selected_result_session_id = None
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def render_analytics_page() -> None:
    """Render Performance Analytics from real saved interview data."""
    user = st.session_state.user
    st.title("📊 Performance Analytics")

    analytics = database.get_user_analytics(user["id"])
    if analytics["completed_sessions"] == 0:
        st.info("Complete at least one interview to unlock performance charts and progress tracking.")
        return

    total_mins = analytics["total_duration_seconds"] / 60.0
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Completed Sessions", analytics["completed_sessions"])
    m2.metric("Average Technical Score", f"{analytics['average_score']:.1f}/10")
    m3.metric(
        "Average Communication",
        f"{analytics['average_communication_score']:.1f}/10"
        if analytics["average_communication_score"] is not None
        else "N/A",
    )
    m4.metric("Total Practice Time", f"{total_mins:.1f} min")

    trend = analytics["score_trend"]
    if trend:
        st.markdown("### 📈 Score Progress Over Time")
        trend_df = pd.DataFrame(
            [
                {
                    "Session": f"#{item['session_id']} ({item['date']})",
                    "Technical Score": item["score"],
                    "Communication Score": item["communication_score"]
                    if item["communication_score"] is not None
                    else None,
                }
                for item in trend
            ]
        ).set_index("Session")
        st.line_chart(
            trend_df,
            alt="Technical and communication scores across completed interviews over time.",
        )

    role_breakdown = analytics["role_breakdown"]
    if role_breakdown:
        st.markdown("### 🎯 Average Score by Role")
        role_df = pd.DataFrame(
            {
                "Role": list(role_breakdown.keys()),
                "Average Score": list(role_breakdown.values()),
            }
        ).set_index("Role")
        st.bar_chart(
            role_df,
            alt="Average technical interview score for each practiced role.",
        )
