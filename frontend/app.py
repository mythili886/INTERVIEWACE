import sys
from pathlib import Path

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import streamlit as st

from backend import database
from frontend import state, styles
from frontend.pages import analytics_pages, dashboard_pages, interview_pages, public_pages


st.set_page_config(
    page_title="INTERVIEWACE",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

database.initialize_database()
state.init_session_state()
styles.apply_theme(st.session_state.get("theme", "light"))

user = st.session_state.get("user")

# =========================================================
# SIDEBAR NAVIGATION
# =========================================================

with st.sidebar:
    st.markdown('<div class="brand">✦ InterviewAce</div>', unsafe_allow_html=True)
    st.caption("PRACTISE BEFORE THE REAL INTERVIEW")

    if user is None:
        selected_public = st.radio(
            "ACCOUNT & OVERVIEW",
            state.PUBLIC_PAGES,
            index=state.PUBLIC_PAGES.index(st.session_state.public_page),
        )
        if selected_public != st.session_state.public_page:
            st.session_state.public_page = selected_public
            st.rerun()
    else:
        st.caption(f"Signed in as **{user.get('full_name') or user['username']}**")
        selected_page = st.radio(
            "NAVIGATION",
            state.APP_PAGES,
            index=state.APP_PAGES.index(st.session_state.page),
        )
        if selected_page != st.session_state.page:
            st.session_state.page = selected_page
            st.session_state.camera_active = False
            st.rerun()

        st.divider()
        theme_label = "🌙 Switch to Dark Mode" if st.session_state.theme == "light" else "☀️ Switch to Light Mode"
        if st.button(theme_label, use_container_width=True):
            new_theme = "dark" if st.session_state.theme == "light" else "light"
            database.update_user_settings(user["id"], theme=new_theme)
            st.session_state.theme = new_theme
            st.session_state.user["theme"] = new_theme
            st.rerun()

        if st.button("🚪 Logout", use_container_width=True):
            state.logout_current_user()
            st.rerun()

    st.divider()
    st.caption("InterviewAce · AI Interview Platform")


# =========================================================
# TOP HEADER
# =========================================================

role_badge = (
    f"Target: {user.get('target_role', 'Python Developer')}"
    if user
    else "AI-Powered Interview Coach"
)
st.markdown(
    f"""
    <div class="topbar">
        <div>
            <b style="font-size:21px;color:#2168d5;">✦ InterviewAce</b>
            <div class="muted" style="font-size:12px;">Practise Before the Real Interview</div>
        </div>
        <div class="muted" style="font-size:13px;">{role_badge}</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# PAGE ROUTER (14 PAGES)
# =========================================================

if user is None:
    page = st.session_state.public_page
    if page == "Landing":
        public_pages.render_landing_page()
    elif page == "Login":
        public_pages.render_login_page()
    elif page == "Register":
        public_pages.render_register_page()
    elif page == "Forgot Password":
        public_pages.render_forgot_password_page()
else:
    page = st.session_state.page
    if page == "Dashboard":
        dashboard_pages.render_dashboard_page()
    elif page == "Daily Practice":
        interview_pages.render_daily_practice_page()
    elif page == "Mock Interview":
        interview_pages.render_mock_interview_page()
    elif page == "Voice Interview":
        interview_pages.render_voice_interview_page()
    elif page == "Video Interview":
        interview_pages.render_video_interview_page()
    elif page == "Interview Results":
        analytics_pages.render_results_page()
    elif page == "Interview History":
        analytics_pages.render_history_page()
    elif page == "Performance Analytics":
        analytics_pages.render_analytics_page()
    elif page == "User Profile":
        dashboard_pages.render_profile_page()
    elif page == "Settings":
        dashboard_pages.render_settings_page()
