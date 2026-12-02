import streamlit as st


def apply_theme(theme: str = "light") -> None:
    """Apply consistent Light or Dark UI styling across INTERVIEWACE."""
    is_dark = str(theme).lower() == "dark"

    if is_dark:
        bg_app = "#0b1120"
        bg_card = "#131c31"
        bg_subtle = "#1a2540"
        bg_hero = "linear-gradient(125deg, #131c31 0%, #182848 100%)"
        bg_preview = "linear-gradient(145deg, #16223d, #0f172a)"
        border = "#263554"
        text_main = "#eef3ff"
        text_muted = "#9db0cf"
        accent = "#4b8df8"
        accent_hover = "#2f74e6"
        accent_soft = "#1c3259"
        sidebar_bg = "#090e1a"
        input_bg = "#17223b"
        good_bg = "#102d22"
        good_border = "#1e6f4c"
        bad_bg = "#35171b"
        bad_border = "#7d2b35"
        neutral_bg = "#172845"
        neutral_border = "#2c4c80"
    else:
        bg_app = "#f5f7fc"
        bg_card = "#ffffff"
        bg_subtle = "#f3f6ff"
        bg_hero = "linear-gradient(120deg, #ffffff 0%, #eaf1ff 100%)"
        bg_preview = "linear-gradient(145deg, #e4edff, #f6f8ff)"
        border = "#e4eaf4"
        text_main = "#17233d"
        text_muted = "#6e7c94"
        accent = "#2168d5"
        accent_hover = "#1555b8"
        accent_soft = "#e7efff"
        sidebar_bg = "#172033"
        input_bg = "#ffffff"
        good_bg = "#eaf8f0"
        good_border = "#ccebd8"
        bad_bg = "#fff1f0"
        bad_border = "#ffd9d6"
        neutral_bg = "#eef4ff"
        neutral_border = "#d9e6ff"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', sans-serif;
        }}

        .stApp {{
            background: {bg_app};
            color: {text_main};
        }}

        .block-container {{
            max-width: 1460px;
            padding: 1.35rem 2rem 3rem;
        }}

        #MainMenu, footer {{
            visibility: hidden;
        }}

        header[data-testid="stHeader"] {{
            background: transparent;
        }}

        h1, h2, h3, h4, p, li, label, span {{
            color: {text_main};
        }}

        .muted {{
            color: {text_muted} !important;
        }}

        .brand {{
            font-size: 25px;
            font-weight: 800;
            color: #6ea8fe !important;
            padding: 6px 0 12px;
        }}

        .topbar {{
            background: {bg_card};
            border: 1px solid {border};
            padding: 16px 24px;
            border-radius: 16px;
            margin-bottom: 22px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }}

        .hero {{
            background: {bg_hero};
            border: 1px solid {border};
            padding: 38px;
            border-radius: 22px;
            min-height: 330px;
        }}

        .eyebrow {{
            display: inline-block;
            background: {accent_soft};
            color: {accent} !important;
            border-radius: 30px;
            padding: 8px 14px;
            font-size: 12px;
            font-weight: 800;
            margin-bottom: 16px;
        }}

        .hero h1 {{
            font-size: clamp(30px, 3.8vw, 50px);
            font-weight: 800;
            line-height: 1.14;
            letter-spacing: -1.4px;
            margin: 0 0 16px;
        }}

        .hero h1 span {{
            color: {accent} !important;
        }}

        .hero p {{
            color: {text_muted} !important;
            font-size: 16px;
            line-height: 1.75;
        }}

        .preview-panel {{
            background: {bg_preview};
            border: 1px solid {border};
            border-radius: 22px;
            padding: 20px;
            min-height: 330px;
            display: flex;
            align-items: center;
        }}

        .preview-inner {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 16px;
            padding: 24px;
            width: 100%;
            box-shadow: 0 10px 30px rgba(15, 30, 60, 0.08);
        }}

        .preview-question {{
            background: {bg_subtle};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 16px;
            line-height: 1.55;
            font-weight: 600;
        }}

        .wave {{
            color: {accent} !important;
            text-align: center;
            font-size: 26px;
            letter-spacing: 5px;
            padding: 14px;
        }}

        .feature-card, .panel, .auth-card {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 12px;
        }}

        .feature-card {{
            min-height: 165px;
        }}

        .feature-card p {{
            color: {text_muted} !important;
            font-size: 14px;
            line-height: 1.65;
        }}

        .feature-icon {{
            font-size: 28px;
        }}

        .video-panel {{
            background: #0d1322;
            border: 1px solid {border};
            border-radius: 16px;
            padding: 10px;
            color: #ffffff;
        }}

        .chat-bubble {{
            background: {bg_subtle};
            border: 1px solid {border};
            border-radius: 13px;
            padding: 14px;
            margin-bottom: 10px;
        }}

        .feedback-good {{
            background: {good_bg};
            border: 1px solid {good_border};
            border-radius: 13px;
            padding: 14px;
            margin-bottom: 10px;
        }}

        .feedback-bad {{
            background: {bad_bg};
            border: 1px solid {bad_border};
            border-radius: 13px;
            padding: 14px;
            margin-bottom: 10px;
        }}

        .feedback-neutral {{
            background: {neutral_bg};
            border: 1px solid {neutral_border};
            border-radius: 13px;
            padding: 14px;
            margin-bottom: 10px;
        }}

        .stButton > button {{
            background: {accent};
            color: #ffffff !important;
            border: none;
            border-radius: 10px;
            min-height: 42px;
            font-weight: 700;
        }}

        .stButton > button:hover {{
            background: {accent_hover};
            color: #ffffff !important;
            border: none;
        }}

        .stDownloadButton > button {{
            border-radius: 10px;
            min-height: 42px;
            font-weight: 700;
        }}

        div[data-testid="stMetric"] {{
            background: {bg_card};
            border: 1px solid {border};
            padding: 14px;
            border-radius: 14px;
        }}

        [data-testid="stSidebar"] {{
            background: {sidebar_bg};
        }}

        [data-testid="stSidebar"] * {{
            color: #eef3ff !important;
        }}

        div[data-baseweb="input"] > div,
        div[data-baseweb="textarea"] > div,
        div[data-baseweb="select"] > div {{
            background-color: {input_bg};
            color: {text_main};
            border-color: {border};
        }}

        .footer {{
            color: {text_muted} !important;
            text-align: center;
            padding: 24px;
            font-size: 13px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
