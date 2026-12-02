import streamlit as st

from backend import auth, questions as question_bank
from frontend import state


def render_landing_page() -> None:
    """Render the public Landing Page preserving the hero and feature showcase."""
    hero_left, hero_right = st.columns([1.05, 0.95], gap="large")

    with hero_left:
        st.markdown(
            """
            <div class="hero">
                <div class="eyebrow">✦ AI-POWERED INTERVIEW PREPARATION</div>
                <h1>Ace Your Next<br>Interview with<br><span>Confidence.</span></h1>
                <p>
                    Practice technical, voice, and video interviews tailored to your role,
                    resume, and target job description — with real Gemini evaluation,
                    communication analytics, and downloadable PDF progress reports.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            if st.button("🚀 Get Started (Register)", type="primary", use_container_width=True):
                st.session_state.public_page = "Register"
                st.rerun()
        with c2:
            if st.button("🔐 Sign In", use_container_width=True):
                st.session_state.public_page = "Login"
                st.rerun()

    with hero_right:
        st.markdown(
            """
            <div class="preview-panel">
                <div class="preview-inner">
                    <div style="color:#2168d5;font-weight:800;">🎙️ AI INTERVIEW PRACTICE</div>
                    <br>
                    <div class="preview-question">
                        Explain how Python decorators work and when you would use one in production.
                    </div>
                    <div class="wave">▁ ▃ ▅ ▇ ▅ ▃ ▆ ▄ ▂</div>
                    <hr>
                    <div style="display:flex;justify-content:space-between;">
                        <b>✦ Gemini Evaluation</b>
                        <b>✓ Strengths &amp; Weaknesses</b>
                    </div>
                    <br>
                    <div style="display:flex;justify-content:space-between;">
                        <b>📊 Speech Analytics</b>
                        <b>📄 PDF Reports</b>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("## Everything You Need to Prepare")
    st.markdown(
        '<p class="muted">Structured preparation across text, voice, and camera-assisted mock interviews.</p>',
        unsafe_allow_html=True,
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">📚</div>
                <h3>Role &amp; Resume Practice</h3>
                <p>Beginner to Advanced questions for Python, Java, Web, and Data Analyst roles, plus Resume &amp; JD tailoring.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">🎙️</div>
                <h3>Voice &amp; Video Coaching</h3>
                <p>Spoken AI questions, microphone recording with transcription, communication metrics, and opt-in webcam framing tips.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-icon">📊</div>
                <h3>Progress &amp; PDF Reports</h3>
                <p>Track technical and communication scores over time and export detailed interview reports as PDFs.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="footer">© InterviewAce · Practise Before the Real Interview</div>',
        unsafe_allow_html=True,
    )


def render_login_page() -> None:
    """Render the Login Page."""
    _, center, _ = st.columns([1, 1.4, 1])
    with center:
        st.markdown('<div class="auth-card">', unsafe_allow_html=True)
        st.subheader("🔐 Sign In to InterviewAce")
        st.caption("Access your personalized dashboard, history, and analytics.")

        with st.form("login_form"):
            identifier = st.text_input("Email or Username", placeholder="you@example.com")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)

        if submitted:
            try:
                user, token = auth.login_user(identifier, password)
                state.set_authenticated_user(user, token)
                st.success("Signed in successfully!")
                st.rerun()
            except Exception as error:
                st.error(str(error))

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Create Account", use_container_width=True):
                st.session_state.public_page = "Register"
                st.rerun()
        with b2:
            if st.button("Forgot Password?", use_container_width=True):
                st.session_state.public_page = "Forgot Password"
                st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def render_register_page() -> None:
    """Render the Registration Page."""
    _, center, _ = st.columns([0.8, 1.8, 0.8])
    with center:
        st.markdown('<div class="auth-card">', unsafe_allow_html=True)
        st.subheader("📝 Create Your InterviewAce Account")
        st.caption("Your interview history and scores are securely stored per account.")

        with st.form("register_form"):
            col1, col2 = st.columns(2)
            with col1:
                full_name = st.text_input("Full Name", placeholder="Alex Sharma")
                username = st.text_input("Username", placeholder="alex_dev")
                target_role = st.selectbox("Target Role", question_bank.get_roles())
                password = st.text_input("Password (min 6 chars)", type="password")
            with col2:
                email = st.text_input("Email Address", placeholder="alex@example.com")
                experience_level = st.selectbox(
                    "Experience Level",
                    question_bank.get_difficulties(),
                )
                security_question = st.selectbox(
                    "Recovery Security Question",
                    auth.SECURITY_QUESTIONS,
                )
                confirm_password = st.text_input("Confirm Password", type="password")

            security_answer = st.text_input(
                "Security Answer (used for local password recovery)",
                placeholder="Enter a memorable answer",
            )
            submitted = st.form_submit_button(
                "Create Account",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            if password != confirm_password:
                st.error("Passwords do not match.")
            else:
                try:
                    auth.register_user(
                        username=username,
                        email=email,
                        password=password,
                        full_name=full_name,
                        target_role=target_role,
                        experience_level=experience_level,
                        security_question=security_question,
                        security_answer=security_answer,
                    )
                    user, token = auth.login_user(username, password)
                    state.set_authenticated_user(user, token)
                    st.success("Account created! Welcome to InterviewAce.")
                    st.rerun()
                except Exception as error:
                    st.error(str(error))

        if st.button("Already have an account? Sign In", use_container_width=True):
            st.session_state.public_page = "Login"
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def render_forgot_password_page() -> None:
    """Render the Forgot Password Page using security question or local reset code."""
    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        st.markdown('<div class="auth-card">', unsafe_allow_html=True)
        st.subheader("🔑 Reset Your Password")
        st.caption("Recover access securely using your security question or a local reset code.")

        tab_sec, tab_code = st.tabs(["Security Question", "Local Reset Code"])

        with tab_sec:
            email_q = st.text_input("Registered Email", key="fp_email_q")
            if st.button("Load Security Question", use_container_width=True):
                try:
                    question = auth.get_recovery_question(email_q)
                    st.session_state["fp_loaded_question"] = question
                except Exception as error:
                    st.session_state.pop("fp_loaded_question", None)
                    st.error(str(error))

            if st.session_state.get("fp_loaded_question"):
                st.info(f"Question: {st.session_state['fp_loaded_question']}")
                with st.form("fp_sec_form"):
                    ans = st.text_input("Your Answer")
                    new_pw = st.text_input("New Password", type="password")
                    confirm_pw = st.text_input("Confirm New Password", type="password")
                    reset_btn = st.form_submit_button("Reset Password", type="primary", use_container_width=True)
                if reset_btn:
                    if new_pw != confirm_pw:
                        st.error("Passwords do not match.")
                    else:
                        try:
                            auth.reset_password_with_security_answer(email_q, ans, new_pw)
                            st.session_state.pop("fp_loaded_question", None)
                            st.success("Password updated! You can now sign in.")
                        except Exception as error:
                            st.error(str(error))

        with tab_code:
            email_c = st.text_input("Registered Email", key="fp_email_c")
            if st.button("Generate Reset Code", use_container_width=True):
                try:
                    code = auth.issue_password_reset_code(email_c)
                    st.info(
                        f"Your temporary reset code (valid 30 mins): **{code}** "
                        "(Displayed locally since email delivery is not configured.)"
                    )
                except Exception as error:
                    st.error(str(error))

            with st.form("fp_code_form"):
                code_input = st.text_input("6-Digit Reset Code")
                new_pw_c = st.text_input("New Password", type="password")
                confirm_pw_c = st.text_input("Confirm New Password", type="password")
                submit_c = st.form_submit_button("Verify Code & Reset Password", type="primary", use_container_width=True)

            if submit_c:
                if new_pw_c != confirm_pw_c:
                    st.error("Passwords do not match.")
                else:
                    try:
                        auth.reset_password_with_code(email_c, code_input, new_pw_c)
                        st.success("Password reset successfully! Please sign in.")
                    except Exception as error:
                        st.error(str(error))

        if st.button("← Back to Sign In", use_container_width=True):
            st.session_state.public_page = "Login"
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)
