import json
import re

from google import genai

from backend.config import GEMINI_API_KEY, GEMINI_MODEL, validate_gemini_config

_client = None


def get_client():
    """Lazily initialize and return the Gemini client after validating config."""
    global _client
    validate_gemini_config()
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def _strip_code_fences(text: str) -> str:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _sanitize_error(error: Exception) -> str:
    msg = str(error)
    if GEMINI_API_KEY and GEMINI_API_KEY in msg:
        msg = msg.replace(GEMINI_API_KEY, "[REDACTED]")
    return msg


def _normalize_str_list(value) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def evaluate_answer(
    question,
    answer,
    role,
    difficulty="Intermediate",
    resume_text="",
    job_description="",
):
    """Evaluate a candidate's interview answer using Gemini and return structured feedback."""
    if not answer or not answer.strip():
        raise ValueError("Answer cannot be empty.")

    context_blocks = []
    if resume_text and resume_text.strip():
        context_blocks.append(f"Candidate Resume Context:\n{resume_text.strip()[:1500]}")
    if job_description and job_description.strip():
        context_blocks.append(f"Target Job Description:\n{job_description.strip()[:1500]}")
    extra_context = ("\n\n" + "\n\n".join(context_blocks)) if context_blocks else ""

    prompt = f"""
You are a professional technical interviewer and interview coach.

Candidate role: {role}
Difficulty level: {difficulty}
Interview question: {question}
Candidate answer: {answer}{extra_context}

Evaluate the answer fairly, accurately, and constructively.

Return ONLY valid JSON in this exact format:

{{
    "score": 0,
    "rating": "Needs Improvement",
    "verdict": "Incorrect",
    "strengths": [],
    "weaknesses": [],
    "improvements": [],
    "feedback": "",
    "sample_answer": "",
    "coach_message": ""
}}

Rules:
- Score must be a number between 0 and 10.
- Rating should be one of: Excellent, Good, Fair, Needs Improvement.
- Verdict must be one of: Correct, Partially Correct, Incorrect.
- Evaluate technical accuracy, relevance, completeness, and clarity.
- If the answer is empty in meaning, incorrect, or unrelated, say so clearly and score accordingly.
- Do not praise an incorrect answer as correct.
- strengths: list 1-3 concrete positive points (empty list if none).
- weaknesses: list 1-3 specific gaps, inaccuracies, or missing concepts.
- improvements: list 1-3 actionable steps to improve the answer.
- feedback: clear explanation of what is right/wrong and the core concept.
- sample_answer: practical, concise ideal sample answer for this role and difficulty.
- coach_message: short spoken message addressed directly to the candidate.
- Never infer emotions, stress, confidence, or personality from the answer.
- Return valid JSON only. No Markdown code fences.
"""

    try:
        client = get_client()
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )

        result_text = _strip_code_fences(response.text or "")
        result = json.loads(result_text)

        required_fields = [
            "score",
            "rating",
            "verdict",
            "strengths",
            "weaknesses",
            "improvements",
            "feedback",
            "sample_answer",
            "coach_message",
        ]

        for field in required_fields:
            if field not in result:
                if field == "weaknesses":
                    result["weaknesses"] = []
                else:
                    raise ValueError(f"Missing field: {field}")

        result["score"] = round(max(0.0, min(10.0, float(result["score"]))), 1)
        result["strengths"] = _normalize_str_list(result["strengths"])
        result["weaknesses"] = _normalize_str_list(result["weaknesses"])
        result["improvements"] = _normalize_str_list(result["improvements"])

        if result["verdict"] not in ["Correct", "Partially Correct", "Incorrect"]:
            result["verdict"] = "Partially Correct"

        result["rating"] = str(result["rating"]).strip() or "Fair"
        result["feedback"] = str(result["feedback"]).strip()
        result["sample_answer"] = str(result["sample_answer"]).strip()
        result["coach_message"] = str(result["coach_message"]).strip()

        return result

    except Exception as error:
        raise RuntimeError(f"Gemini evaluation failed: {_sanitize_error(error)}") from error


def generate_questions(
    role: str,
    difficulty: str = "Intermediate",
    count: int = 5,
    resume_text: str = "",
    job_description: str = "",
) -> list[str]:
    """Generate role-based, difficulty-calibrated interview questions with optional resume/JD context."""
    count = max(5, min(10, int(count)))

    context_parts = []
    if resume_text and resume_text.strip():
        context_parts.append(f"Candidate Resume:\n{resume_text.strip()[:2000]}")
    if job_description and job_description.strip():
        context_parts.append(f"Job Description:\n{job_description.strip()[:2000]}")
    context_text = ("\n\n" + "\n\n".join(context_parts)) if context_parts else ""

    prompt = f"""
You are a senior technical interviewer designing a structured mock interview.

Target Role: {role}
Difficulty Level: {difficulty}
Number of Questions: {count}{context_text}

Generate exactly {count} distinct, realistic technical interview questions tailored to the role and difficulty level.
If resume or job description context is provided, include relevant questions grounded in those skills, projects, or requirements.

Return ONLY a valid JSON array of {count} question strings, with no markdown fences and no extra commentary.
"""

    try:
        client = get_client()
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )
        raw = _strip_code_fences(response.text or "")
        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            raise ValueError("Gemini did not return a JSON list of questions.")

        questions = [str(q).strip() for q in parsed if str(q).strip()]
        if not questions:
            raise ValueError("Gemini returned an empty question list.")
        return questions[:count]
    except Exception as error:
        raise RuntimeError(f"Gemini question generation failed: {_sanitize_error(error)}") from error


def generate_followup_question(
    question: str,
    answer: str,
    role: str,
    difficulty: str = "Intermediate",
) -> str:
    """Generate one concise technical follow-up question based on the candidate's answer."""
    if not answer or not answer.strip():
        raise ValueError("Answer is required to generate a follow-up question.")

    prompt = f"""
You are a technical interviewer for a {role} ({difficulty}) interview.
Original Question: {question}
Candidate Answer: {answer}

Ask ONE concise, relevant technical follow-up question that probes deeper into what the candidate mentioned or missed.
Return ONLY the follow-up question text (no quotes, no numbering, no markdown).
"""
    try:
        client = get_client()
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )
        followup = (response.text or "").strip().strip('"').strip()
        if not followup:
            raise ValueError("Empty follow-up question received.")
        return followup
    except Exception as error:
        raise RuntimeError(f"Follow-up question generation failed: {_sanitize_error(error)}") from error


def generate_overall_summary(
    role: str,
    difficulty: str,
    qa_results: list[dict],
    communication_summary: dict | None = None,
) -> str:
    """Generate a concise overall interview summary from saved results."""
    if not qa_results:
        return "No answered questions to summarize."

    avg_score = sum(float(r.get("score") or 0) for r in qa_results) / len(qa_results)
    compact_items = [
        {
            "q": (r.get("question") or "")[:120],
            "score": r.get("score"),
            "verdict": r.get("verdict"),
            "weaknesses": r.get("weaknesses", [])[:2],
        }
        for r in qa_results[:10]
    ]

    prompt = f"""
Summarize this completed {role} ({difficulty}) mock interview in 3-4 concise, constructive sentences.
Average Technical Score: {avg_score:.1f}/10
Question Outcomes: {json.dumps(compact_items)}
Communication Summary: {json.dumps(communication_summary or {})}

Highlight overall readiness, top technical themes to reinforce, and practical next steps. Plain text only.
"""
    try:
        client = get_client()
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
        )
        summary = (response.text or "").strip()
        if summary:
            return summary
    except Exception:
        pass

    return (
        f"Completed {len(qa_results)} questions for {role} ({difficulty}) "
        f"with an average technical score of {avg_score:.1f}/10. "
        "Review the question-by-question weaknesses and ideal sample answers to target your next practice session."
    )
