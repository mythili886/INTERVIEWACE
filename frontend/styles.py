import streamlit as st


def apply_theme(theme: str = "light") -> None:
    """Apply consistent Light or Dark UI styling across INTERVIEWACE."""
    is_dark = str(theme).lower() == "dark"

    if is_dark:
        bg_app = "#0b1220"
        bg_card = "#111c2e"
        bg_subtle = "#17263d"
        bg_hero = "linear-gradient(135deg, #111c2e 0%, #172b4b 100%)"
        bg_preview = "linear-gradient(145deg, #172b49, #101a2b)"
        border = "#263852"
        text_main = "#f1f5fb"
        text_muted = "#a4b3c8"
        accent = "#5792ff"
        accent_hover = "#3979ed"
        accent_soft = "#1b3151"
        sidebar_bg = "#091321"
        input_bg = "#142238"
        good_bg = "#102d22"
        good_border = "#1e6f4c"
        bad_bg = "#35171b"
        bad_border = "#7d2b35"
        neutral_bg = "#172845"
        neutral_border = "#2c4c80"
        shadow = "0 14px 36px rgba(0, 0, 0, 0.22)"
        focus_ring = "rgba(87, 146, 255, 0.24)"
        violet = "#b39aff"
    else:
        bg_app = "#f4f7fb"
        bg_card = "#ffffff"
        bg_subtle = "#f5f7fc"
        bg_hero = "linear-gradient(135deg, #ffffff 0%, #eef3ff 65%, #f3efff 100%)"
        bg_preview = "linear-gradient(145deg, #eaf0ff, #f6f7ff)"
        border = "#e2e8f1"
        text_main = "#14243d"
        text_muted = "#66758c"
        accent = "#2864e8"
        accent_hover = "#1e50c2"
        accent_soft = "#eaf0ff"
        sidebar_bg = "#10213b"
        input_bg = "#ffffff"
        good_bg = "#eaf8f0"
        good_border = "#ccebd8"
        bad_bg = "#fff1f0"
        bad_border = "#ffd9d6"
        neutral_bg = "#eef4ff"
        neutral_border = "#d9e6ff"
        shadow = "0 12px 32px rgba(20, 36, 61, 0.07)"
        focus_ring = "rgba(40, 100, 232, 0.18)"
        violet = "#7357d9"

    st.markdown(
        f"""
        <style>
        :root {{
            color-scheme: {'dark' if is_dark else 'light'};
        }}

        html, body, [class*="css"], button, input, textarea {{
            font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }}

        .stApp {{
            background: {bg_app};
            color: {text_main};
        }}

        .block-container {{
            max-width: 1380px;
            padding: 1.6rem clamp(1rem, 3vw, 2.6rem) 3.5rem;
        }}

        #MainMenu, footer {{
            visibility: hidden;
        }}

        header[data-testid="stHeader"] {{
            background: {bg_app};
        }}

        h1, h2, h3, h4, p, li, label {{
            color: {text_main};
        }}

        h1, h2, h3, h4 {{
            letter-spacing: -0.035em;
        }}

        h1 {{ font-weight: 800; }}
        h2 {{ font-weight: 750; }}
        p, li {{ line-height: 1.65; }}

        a {{ color: {accent}; }}
        a:hover {{ color: {accent_hover}; }}

        ::selection {{
            color: {text_main};
            background: {accent_soft};
        }}

        .muted {{
            color: {text_muted} !important;
        }}

        .brand {{
            font-size: 24px;
            font-weight: 800;
            color: #6ea8fe !important;
            letter-spacing: -0.045em;
            padding: 8px 0 16px;
        }}

        .topbar {{
            background: {bg_card};
            border: 1px solid {border};
            padding: 16px 22px;
            border-radius: 18px;
            margin-bottom: 26px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 14px;
            box-shadow: {shadow};
        }}

        .hero {{
            background: {bg_hero};
            border: 1px solid {border};
            padding: clamp(26px, 4vw, 48px);
            border-radius: 24px;
            min-height: 330px;
            box-shadow: {shadow};
        }}

        .eyebrow {{
            display: inline-block;
            background: {accent_soft};
            color: {accent} !important;
            border-radius: 999px;
            padding: 7px 12px;
            font-size: 12px;
            font-weight: 800;
            margin-bottom: 16px;
            letter-spacing: 0.035em;
        }}

        .hero h1 {{
            font-size: clamp(30px, 3.8vw, 50px);
            font-weight: 800;
            line-height: 1.14;
            letter-spacing: -0.055em;
            margin: 0 0 16px;
        }}

        .hero h1 span {{
            color: {violet} !important;
        }}

        .hero p {{
            color: {text_muted} !important;
            font-size: 16px;
            line-height: 1.75;
            max-width: 62ch;
        }}

        .preview-panel {{
            background: {bg_preview};
            border: 1px solid {border};
            border-radius: 24px;
            padding: 22px;
            min-height: 330px;
            display: flex;
            align-items: center;
            box-shadow: {shadow};
        }}

        .preview-inner {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 18px;
            padding: 24px;
            width: 100%;
            box-shadow: {shadow};
        }}

        .preview-question {{
            background: {bg_subtle};
            border: 1px solid {border};
            border-radius: 14px;
            padding: 17px;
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
            border-radius: 18px;
            padding: 22px;
            margin-bottom: 16px;
            box-shadow: {shadow};
        }}

        .feature-card {{
            min-height: 175px;
            transition: transform 160ms ease, border-color 160ms ease, box-shadow 160ms ease;
        }}

        .feature-card:hover {{
            transform: translateY(-2px);
            border-color: {accent};
            box-shadow: 0 16px 36px rgba(20, 36, 61, 0.11);
        }}

        .feature-card p {{
            color: {text_muted} !important;
            font-size: 14px;
            line-height: 1.65;
        }}

        .feature-icon {{
            font-size: 27px;
            line-height: 1;
            margin-bottom: 10px;
        }}

        .auth-card {{
            max-width: 620px;
            margin-left: auto;
            margin-right: auto;
            padding: clamp(22px, 4vw, 34px);
        }}

        .video-panel {{
            background: #0d1322;
            border: 1px solid {border};
            border-radius: 18px;
            padding: 12px;
            color: #ffffff;
            box-shadow: {shadow};
        }}

        .chat-bubble {{
            background: {bg_subtle};
            border: 1px solid {border};
            border-radius: 14px;
            padding: 16px;
            margin-bottom: 12px;
        }}

        .feedback-good {{
            background: {good_bg};
            border: 1px solid {good_border};
            border-radius: 14px;
            padding: 16px;
            margin-bottom: 12px;
        }}

        .feedback-bad {{
            background: {bad_bg};
            border: 1px solid {bad_border};
            border-radius: 14px;
            padding: 16px;
            margin-bottom: 12px;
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
            border: 1px solid {accent};
            border-radius: 11px;
            min-height: 44px;
            font-weight: 700;
            padding: 0.55rem 1rem;
            transition: background 140ms ease, transform 140ms ease, box-shadow 140ms ease;
            box-shadow: 0 4px 10px {focus_ring};
        }}

        .stButton > button:hover {{
            background: {accent_hover};
            color: #ffffff !important;
            border-color: {accent_hover};
            transform: translateY(-1px);
            box-shadow: 0 7px 16px {focus_ring};
        }}

        .stButton > button:focus-visible,
        .stDownloadButton > button:focus-visible {{
            outline: 3px solid {focus_ring};
            outline-offset: 2px;
        }}

        .stDownloadButton > button {{
            border-radius: 11px;
            min-height: 44px;
            font-weight: 700;
        }}

        div[data-testid="stMetric"] {{
            background: {bg_card};
            border: 1px solid {border};
            padding: 18px;
            border-radius: 16px;
            box-shadow: {shadow};
        }}

        div[data-testid="stMetricLabel"] {{
            color: {text_muted};
            font-weight: 600;
        }}

        div[data-testid="stMetricValue"] {{
            color: {text_main};
            font-weight: 750;
            letter-spacing: -0.04em;
        }}

        [data-testid="stSidebar"] {{
            background: {sidebar_bg};
        }}

        [data-testid="stSidebar"] * {{
            color: #eef3ff !important;
        }}

        [data-testid="stSidebar"] [data-testid="stRadio"] label {{
            border-radius: 10px;
        }}

        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
            background: rgba(255, 255, 255, 0.08);
        }}

        div[data-baseweb="input"] > div,
        div[data-baseweb="textarea"] > div,
        div[data-baseweb="select"] > div {{
            background-color: {input_bg};
            color: {text_main};
            border-color: {border};
            border-radius: 11px;
        }}

        div[data-baseweb="input"] > div:focus-within,
        div[data-baseweb="textarea"] > div:focus-within,
        div[data-baseweb="select"] > div:focus-within {{
            border-color: {accent};
            box-shadow: 0 0 0 3px {focus_ring};
        }}

        input, textarea {{
            color: {text_main} !important;
        }}

        [data-testid="stForm"] {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 18px;
            padding: clamp(16px, 2.5vw, 24px);
            box-shadow: {shadow};
        }}

        [data-testid="stDataFrame"],
        [data-testid="stTable"] {{
            border: 1px solid {border};
            border-radius: 14px;
            overflow: hidden;
        }}

        [data-testid="stTabs"] [role="tablist"] {{
            gap: 8px;
            border-bottom-color: {border};
        }}

        [data-testid="stTabs"] button[role="tab"] {{
            border-radius: 10px 10px 0 0;
            font-weight: 650;
        }}

        [data-testid="stExpander"] {{
            background: {bg_card};
            border: 1px solid {border};
            border-radius: 14px;
            overflow: hidden;
        }}

        [data-testid="stAlert"] {{
            border-radius: 13px;
        }}

        [data-testid="stProgressBar"] > div > div {{
            background: {accent};
            border-radius: 999px;
        }}

        .footer {{
            color: {text_muted} !important;
            text-align: center;
            padding: 30px 16px 16px;
            font-size: 13px;
        }}

        @media (max-width: 760px) {{
            .block-container {{
                padding: 1rem 1rem 2.5rem;
            }}

            .topbar {{
                padding: 14px 16px;
                margin-bottom: 18px;
            }}

            .hero, .preview-panel {{
                min-height: 0;
                border-radius: 18px;
            }}

            .preview-panel {{ padding: 14px; }}
            .preview-inner {{ padding: 18px; }}

            .feature-card, .panel {{
                padding: 18px;
            }}
        }}

        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                scroll-behavior: auto !important;
                transition-duration: 0.01ms !important;
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
