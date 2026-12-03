import html
import io

import pymupdf


def generate_interview_pdf(session_details: dict, candidate_name: str = "Candidate") -> bytes:
    """Generate a formatted, multi-page PDF interview report using PyMuPDF Story."""
    session = session_details.get("session") or {}
    answers = session_details.get("answers") or []

    role = html.escape(str(session.get("role", "Technical Role")))
    mode = html.escape(str(session.get("mode", "Mock Interview")))
    difficulty = html.escape(str(session.get("difficulty", "Intermediate")))
    started_at = html.escape(str(session.get("started_at", ""))[:19].replace("T", " "))
    duration_sec = float(session.get("duration_seconds") or 0.0)
    total_score = float(session.get("total_score") or 0.0)
    comm_score = session.get("communication_score")
    overall_feedback = html.escape(str(session.get("overall_feedback") or ""))
    cand_name = html.escape(str(candidate_name or "Candidate"))

    comm_display = f"{float(comm_score):.1f} / 10" if comm_score is not None else "N/A (Text Mode)"
    mins = int(duration_sec // 60)
    secs = int(duration_sec % 60)
    duration_display = f"{mins}m {secs}s" if duration_sec > 0 else "N/A"

    qa_sections = []
    for idx, ans in enumerate(answers, start=1):
        q_text = html.escape(str(ans.get("question", "")))
        a_text = html.escape(str(ans.get("candidate_answer") or "(No answer recorded)"))
        score = ans.get("score")
        score_str = f"{float(score):.1f}/10" if score is not None else "N/A"
        verdict = html.escape(str(ans.get("verdict") or ans.get("rating") or "Evaluated"))
        feedback = html.escape(str(ans.get("feedback") or ""))
        sample = html.escape(str(ans.get("sample_answer") or ""))

        strengths = ans.get("strengths") or []
        weaknesses = ans.get("weaknesses") or []
        improvements = ans.get("improvements") or []

        def _bullets(items):
            if not items:
                return "<li>None noted</li>"
            return "".join(f"<li>{html.escape(str(item))}</li>" for item in items)

        qa_sections.append(f"""
        <div class="qa-card">
            <h3>Question {idx} &mdash; {score_str} ({verdict})</h3>
            <p><b>Question:</b> {q_text}</p>
            <p><b>Your Answer:</b> {a_text}</p>
            <p><b>AI Feedback:</b> {feedback}</p>
            <p><b>Strengths:</b></p><ul>{_bullets(strengths)}</ul>
            <p><b>Weaknesses:</b></p><ul>{_bullets(weaknesses)}</ul>
            <p><b>Improvements:</b></p><ul>{_bullets(improvements)}</ul>
            <p><b>Ideal Sample Answer:</b> {sample}</p>
        </div>
        """)

    video_obs = session.get("video_observations")
    video_html = ""
    if isinstance(video_obs, dict) and video_obs.get("frames_analyzed", 0) > 0:
        metrics_available = video_obs.get("metrics_available", True) and (
            video_obs.get("face_detection_available", True) is not False
        )
        if metrics_available:
            metrics_html = f"""
            Face Visibility: {video_obs.get('face_visibility', 0)}% |
            Centered Framing: {video_obs.get('centered_framing', 0)}% |
            Face Position & Size: {video_obs.get('face_position_size', video_obs.get('posture_framing', 0))}%
            """
        else:
            metrics_html = (
                "Face/framing metrics were unavailable for this session; "
                "no 0% framing score is reported."
            )
        video_html = f"""
        <h2>Camera Setup Observations</h2>
        <p>{metrics_html}</p>
        <p class="note">Note: These are limited camera framing observations and do not measure emotions, confidence, or honesty.</p>
        """

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
        body {{ font-family: sans-serif; color: #17233d; font-size: 10.5pt; line-height: 1.45; }}
        h1 {{ color: #2168d5; margin-bottom: 4px; font-size: 20pt; }}
        h2 {{ color: #17233d; border-bottom: 1px solid #dbe4f3; padding-bottom: 4px; margin-top: 16px; font-size: 13pt; }}
        h3 {{ color: #2168d5; margin: 0 0 6px 0; font-size: 11.5pt; }}
        .subtitle {{ color: #5b6b84; margin-bottom: 14px; }}
        .summary-table {{ width: 100%; border-collapse: collapse; margin: 10px 0 14px 0; }}
        .summary-table td {{ border: 1px solid #dbe4f3; padding: 8px 10px; background: #f6f9ff; }}
        .qa-card {{ border: 1px solid #dbe4f3; padding: 10px 12px; margin-bottom: 12px; background: #ffffff; }}
        ul {{ margin: 4px 0 8px 18px; padding: 0; }}
        .note {{ color: #5b6b84; font-size: 9pt; font-style: italic; }}
    </style>
    </head>
    <body>
        <h1>INTERVIEWACE &mdash; Performance Report</h1>
        <div class="subtitle">Practise Before the Real Interview | Candidate: {cand_name}</div>

        <table class="summary-table">
            <tr>
                <td><b>Role:</b> {role}</td>
                <td><b>Mode:</b> {mode}</td>
                <td><b>Difficulty:</b> {difficulty}</td>
            </tr>
            <tr>
                <td><b>Technical Score:</b> {total_score:.1f} / 10</td>
                <td><b>Communication Score:</b> {comm_display}</td>
                <td><b>Duration:</b> {duration_display}</td>
            </tr>
            <tr>
                <td colspan="3"><b>Interview Date (UTC):</b> {started_at}</td>
            </tr>
        </table>

        {f'<h2>Overall Summary</h2><p>{overall_feedback}</p>' if overall_feedback else ''}
        {video_html}

        <h2>Question-by-Question Breakdown</h2>
        {''.join(qa_sections) if qa_sections else '<p>No evaluated answers recorded in this session.</p>'}
    </body>
    </html>
    """

    out_buffer = io.BytesIO()
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    story = pymupdf.Story(html=html_content)
    writer = pymupdf.DocumentWriter(out_buffer)

    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(device, None)
        writer.end_page()

    writer.close()
    return out_buffer.getvalue()
