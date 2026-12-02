import html

import streamlit as st

from backend import auth, database, questions as question_bank


def render_dashboard_page() -> None:
    """Render the authenticated user Dashboard."""
    user = st.session_state.user
    display_name = user.get("full_name") or user.get("username")
    analytics = database.get_user_analytics(user["id"])

    st.markdown(
        f"""
        <div class="hero" style="min-height:auto; padding:28px 34px; margin-bottom:20px;">
            <div class="eyebrow">✦ WELCOME BACK, {html.escape(display_name.upper())}</div>
            <h2 style="margin:0 0 8px 0;">Ready for your {html.escape(user.get('target_role', 'Python Developer'))} prep?</h2>
            <p style="margin:0;">
                Choose a practice mode below. All answers, communication metrics, and progress
                are saved privately to your account.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Completed Interviews", analytics["completed_sessions"])
    m2.metric("Avg Technical Score", f"{analytics['average_score']:.1f}/10")
    m3.metric(
        "Avg Communication",
        f"{analytics['average_communication_score']:.1f}/10"
        if analytics["average_communication_score"] is not None
        else "N/A",
    )
    m4.metric("Best Score", f"{analytics['best_score']:.1f}/10")

    st.markdown("### Practice Modes")
    c1, c2, c3, c4 = st.columns(4)

    cards = [
        (c1, "📚", "Daily Practice", "Quick role & difficulty drills with instant Gemini feedback.", "Daily Practice"),
        (c2, "🤖", "Mock Interview", "Full 5–10 question interviews with Resume/JD & follow-ups.", "Mock Interview"),
        (c3, "🎙️", "Voice Interview", "Spoken questions, mic recording, STT, and pace/filler insights.", "Voice Interview"),
        (c4, "🎥", "Video Interview", "Opt-in webcam framing observations + spoken AI coaching.", "Video Interview"),
    ]
    for col, icon, title, desc, target_page in cards:
        with col:
            st.markdown(
                f"""
                <div class="feature-card">
                    <div class="feature-icon">{icon}</div>
                    <h3>{title}</h3>
                    <p>{desc}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(f"Open {title}", key=f"dash_{target_page}", use_container_width=True):
                st.session_state.page = target_page
                st.rerun()

    st.markdown("### Recent Activity")
    recent = database.get_interview_history(limit=5, user_id=user["id"])
    if not recent:
        st.info("No interviews recorded yet. Start a Daily Practice or Mock Interview to see your history here.")
    else:
        for sess in recent:
            col_a, col_b, col_c, col_d = st.columns([2.4, 1.2, 1.2, 1])
            col_a.write(f"**{sess['role']}** · {sess.get('mode', 'Mock Interview')} ({sess.get('difficulty', 'Intermediate')})")
            col_b.write(f"Score: **{float(sess.get('total_score') or 0):.1f}/10**")
            col_c.write(sess["started_at"][:10])
            if col_d.button("View", key=f"dash_view_{sess['id']}", use_container_width=True):
                st.session_state.selected_result_session_id = sess["id"]
                st.session_state.page = "Interview Results"
                st.rerun()


def render_profile_page() -> None:
    """Render the User Profile management page."""
    user = st.session_state.user
    st.title("👤 User Profile")

    col_profile, col_pw = st.columns([1.2, 1], gap="large")

    with col_profile:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.subheader("Profile Details")
        st.caption(f"Username: **{user['username']}** · Email: **{user['email']}**")

        roles = question_bank.get_roles()
        diffs = question_bank.get_difficulties()

        with st.form("profile_form"):
            full_name = st.text_input("Full Name", value=user.get("full_name", ""))
            target_role = st.selectbox(
                "Target Role",
                roles,
                index=roles.index(user["target_role"]) if user.get("target_role") in roles else 0,
            )
            experience_level = st.selectbox(
                "Experience Level",
                diffs,
                index=diffs.index(user["experience_level"]) if user.get("experience_level") in diffs else 0,
            )
            bio = st.text_area("Short Bio / Preparation Goal", value=user.get("bio", ""), height=100)
            sec_q = st.selectbox(
                "Recovery Security Question",
                auth.SECURITY_QUESTIONS,
                index=(
                    auth.SECURITY_QUESTIONS.index(user["security_question"])
                    if user.get("security_question") in auth.SECURITY_QUESTIONS
                    else 0
                ),
            )
            sec_a = st.text_input(
                "New Security Answer (leave blank to keep existing)",
                placeholder="Optional update",
            )
            save_profile = st.form_submit_button("Save Profile", type="primary", use_container_width=True)

        if save_profile:
            try:
                sec_hash = auth.hash_secret(sec_a.strip().lower()) if sec_a.strip() else None
                updated = database.update_user_profile(
                    user_id=user["id"],
                    full_name=full_name,
                    target_role=target_role,
                    experience_level=experience_level,
                    bio=bio,
                    security_question=sec_q,
                    security_answer_hash=sec_hash,
                )
                updated.pop("password_hash", None)
                updated.pop("security_answer_hash", None)
                st.session_state.user = updated
                st.success("Profile updated successfully.")
            except Exception as error:
                st.error(str(error))
        st.markdown("</div>", unsafe_allow_html=True)

    with col_pw:
        st.markdown('<div class="panel">', unsafe_allow_html=True)
        st.subheader("Change Password")
        with st.form("change_pw_form"):
            curr_pw = st.text_input("Current Password", type="password")
            new_pw = st.text_input("New Password", type="password")
            conf_pw = st.text_input("Confirm New Password", type="password")
            pw_submit = st.form_submit_button("Update Password", use_container_width=True)

        if pw_submit:
            if new_pw != conf_pw:
                st.error("New passwords do not match.")
            else:
                try:
                    auth.change_password(user["id"], curr_pw, new_pw)
                    st.success("Password updated successfully.")
                except Exception as error:
                    st.error(str(error))
        st.markdown("</div>", unsafe_allow_html=True)


def render_settings_page() -> None:
    """Render the Settings page (Theme, Preferences, Audio & Camera Consent)."""
    user = st.session_state.user
    st.title("⚙️ Settings")

    diffs = question_bank.get_difficulties()
    langs = ["en-IN", "en-US", "en-GB"]

    st.markdown('<div class="panel">', unsafe_allow_html=True)
    with st.form("settings_form"):
        theme_choice = st.radio(
            "Appearance Theme",
            ["light", "dark"],
            index=0 if st.session_state.get("theme", "light") == "light" else 1,
            format_func=lambda x: "☀️ Light Mode" if x == "light" else "🌙 Dark Mode",
            horizontal=True,
        )

        c1, c2 = st.columns(2)
        with c1:
            pref_diff = st.selectbox(
                "Default Difficulty",
                diffs,
                index=diffs.index(user["preferred_difficulty"]) if user.get("preferred_difficulty") in diffs else 1,
            )
            pref_count = st.slider(
                "Default Questions per Interview",
                min_value=5,
                max_value=10,
                value=max(5, min(10, int(user.get("preferred_question_count", 5)))),
            )
        with c2:
            voice_lang = st.selectbox(
                "Speech Recognition Language",
                langs,
                index=langs.index(user["voice_language"]) if user.get("voice_language") in langs else 0,
            )
            tts_enabled = st.checkbox(
                "Enable Spoken Questions & Voice Coach Feedback (gTTS)",
                value=bool(user.get("tts_enabled", 1)),
            )
            camera_consent = st.checkbox(
                "Remember camera observation consent for Video Interviews",
                value=bool(user.get("camera_consent", 0)),
            )

        submitted = st.form_submit_button("Save Settings", type="primary", use_container_width=True)

    if submitted:
        updated = database.update_user_settings(
            user_id=user["id"],
            theme=theme_choice,
            preferred_difficulty=pref_diff,
            preferred_question_count=pref_count,
            voice_language=voice_lang,
            tts_enabled=tts_enabled,
            camera_consent=camera_consent,
        )
        updated.pop("password_hash", None)
        updated.pop("security_answer_hash", None)
        st.session_state.user = updated
        st.session_state.theme = theme_choice
        st.session_state.difficulty = pref_diff
        st.session_state.camera_permission_granted = camera_consent
        st.success("Settings saved!")
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)
