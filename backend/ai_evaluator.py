import json
import math
import re
import time
from numbers import Real

from google import genai

from backend.config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client(api_key=GEMINI_API_KEY)

MAX_ATTEMPTS = 3
REQUIRED_FIELDS = (
    "score",
    "rating",
    "strengths",
    "improvements",
    "feedback",
    "sample_answer",
)

_JSON_FENCE_PATTERN = re.compile(
    r"^\s*```(?:json)?\s*(.*?)\s*```\s*$",
    re.IGNORECASE | re.DOTALL,
)


def _require_non_empty_text(value, field_name):
    """Return stripped text or raise a clear ValueError for invalid input."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} cannot be empty.")
    return value.strip()


def _build_prompt(question, answer, role):
    """Build the strict JSON evaluation prompt for Gemini."""
    return f"""
    You are an experienced technical interviewer evaluating a candidate.

    Candidate Role: {role}
    Interview Question: {question}
    Candidate Answer: {answer}

    Evaluate the candidate's answer based on:
    - Technical correctness: are the facts and concepts accurate?
    - Relevance: does the answer directly address the question?
    - Clarity: is the explanation easy to follow?
    - Completeness: are the important details covered?

    Return ONLY valid JSON, with no Markdown fences and no extra text,
    in exactly this structure:

    {{
        "score": 0,
        "rating": "Good",
        "strengths": ["Strength 1", "Strength 2"],
        "improvements": ["Improvement 1", "Improvement 2"],
        "feedback": "Detailed feedback",
        "sample_answer": "A relevant improved sample answer"
    }}

    Rules:
    - "score" must be a number between 0 and 10 (decimals allowed).
    - Do not award full marks to incorrect or incomplete answers.
    - "rating" must be a short, non-empty string that matches the score.
    - "strengths" and "improvements" must be non-empty lists of
      non-empty strings.
    - "feedback" must be a constructive, detailed, non-empty string.
    - "sample_answer" must be a practical, relevant, non-empty answer
      that demonstrates the improvements.
    - Be constructive and specific. Suggest practical improvements.
    """


def _extract_response_text(response):
    """Extract non-empty text from a Gemini response object."""
    result_text = getattr(response, "text", None)

    if not isinstance(result_text, str) or not result_text.strip():
        raise ValueError("Gemini returned an empty response.")

    return result_text.strip()


def _strip_markdown_fences(text):
    """Remove a surrounding Markdown code fence, if present."""
    match = _JSON_FENCE_PATTERN.match(text)
    if match:
        return match.group(1).strip()
    return text


def _validate_string_list(value, field_name):
    """Validate a field as a non-empty list of non-empty strings."""
    if not isinstance(value, list) or not value:
        raise ValueError(f"Evaluation field '{field_name}' must be a non-empty list.")

    cleaned = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(
                f"Evaluation field '{field_name}' must contain only non-empty strings."
            )
        cleaned.append(item.strip())

    return cleaned


def _validate_evaluation(result):
    """Validate and normalize a parsed Gemini evaluation."""
    if not isinstance(result, dict):
        raise ValueError("Gemini evaluation must be a JSON object.")

    for field in REQUIRED_FIELDS:
        if field not in result:
            raise ValueError(f"Missing evaluation field: {field}")

    score = result["score"]
    if isinstance(score, bool) or not isinstance(score, Real):
        raise ValueError("Evaluation field 'score' must be a numeric value.")

    if not math.isfinite(score):
        raise ValueError("Evaluation field 'score' must be a finite number.")

    if score < 0 or score > 10:
        raise ValueError("Evaluation field 'score' must be between 0 and 10.")

    rating = _require_non_empty_text(result["rating"], "Evaluation field 'rating'")

    return {
        "score": float(score),
        "rating": rating,
        "strengths": _validate_string_list(
            result["strengths"], "strengths"
        ),
        "improvements": _validate_string_list(
            result["improvements"], "improvements"
        ),
        "feedback": _require_non_empty_text(
            result["feedback"], "Evaluation field 'feedback'"
        ),
        "sample_answer": _require_non_empty_text(
            result["sample_answer"], "Evaluation field 'sample_answer'"
        ),
    }


def _parse_evaluation(response):
    """Parse and validate the JSON payload returned by Gemini."""
    result_text = _extract_response_text(response)
    result_text = _strip_markdown_fences(result_text)

    try:
        result = json.loads(result_text)
    except json.JSONDecodeError as error:
        raise ValueError(
            "Gemini returned an invalid JSON response."
        ) from error

    return _validate_evaluation(result)


def evaluate_answer(question, answer, role):
    """Evaluate a candidate answer with Gemini and return validated feedback.

    Args:
        question: The interview question being answered.
        answer: The candidate's answer.
        role: The role the candidate is interviewing for.

    Returns:
        A dictionary containing score, rating, strengths, improvements,
        feedback, and sample_answer.

    Raises:
        ValueError: If any input is empty or not a non-empty string.
        RuntimeError: If Gemini fails to return a valid evaluation after
            the configured number of attempts.
    """
    question = _require_non_empty_text(question, "Question")
    answer = _require_non_empty_text(answer, "Answer")
    role = _require_non_empty_text(role, "Role")

    prompt = _build_prompt(question, answer, role)

    last_error = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt
            )

            return _parse_evaluation(response)

        except Exception as error:
            last_error = error

            if attempt < MAX_ATTEMPTS:
                print(
                    f"\nGemini evaluation attempt {attempt}/{MAX_ATTEMPTS} "
                    "failed. Retrying..."
                )
                time.sleep(3 * attempt)

    raise RuntimeError(
        f"Answer evaluation failed after {MAX_ATTEMPTS} attempts: {last_error}"
    ) from last_error
