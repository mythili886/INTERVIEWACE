
import json
import re

from google import genai
from backend.config import GEMINI_API_KEY, GEMINI_MODEL


client = genai.Client(api_key=GEMINI_API_KEY)


def evaluate_answer(question, answer, role):
    if not answer or not answer.strip():
        raise ValueError("Answer cannot be empty.")

    prompt = f"""
You are a professional technical interviewer and interview coach.

Candidate role: {role}
Interview question: {question}
Candidate answer: {answer}

Evaluate the answer fairly and constructively.

Return ONLY valid JSON in this exact format:

{{
    "score": 0,
    "rating": "Needs Improvement",
    "verdict": "Incorrect",
    "strengths": [],
    "improvements": [],
    "feedback": "",
    "sample_answer": "",
    "coach_message": ""
}}

Rules:
- Score must be between 0 and 10.
- Verdict must be one of: Correct, Partially Correct, Incorrect.
- Evaluate technical accuracy, relevance, completeness and clarity.
- If the answer is empty in meaning, incorrect, or unrelated, say so clearly.
- Do not praise an incorrect answer as correct.
- Give a simple explanation of the correct concept.
- Give a practical improved sample answer.
- coach_message should be a short spoken message addressed directly to the candidate.
- Never infer emotions, stress, confidence or personality from the answer.
- Be encouraging, specific and professional.
- Return valid JSON only. No Markdown code fences.
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        result_text = (response.text or "").strip()

        result_text = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            result_text,
            flags=re.IGNORECASE
        ).strip()

        result = json.loads(result_text)

        required_fields = [
            "score",
            "rating",
            "verdict",
            "strengths",
            "improvements",
            "feedback",
            "sample_answer",
            "coach_message"
        ]

        for field in required_fields:
            if field not in result:
                raise ValueError(f"Missing field: {field}")

        result["score"] = max(
            0.0,
            min(10.0, float(result["score"]))
        )

        if result["verdict"] not in [
            "Correct",
            "Partially Correct",
            "Incorrect"
        ]:
            result["verdict"] = "Partially Correct"

        return result

    except Exception as error:
        raise RuntimeError(
            f"Gemini evaluation failed: {error}"
        ) from error
