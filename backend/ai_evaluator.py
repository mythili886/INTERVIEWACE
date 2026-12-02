
import json
import time
from google import genai

from backend.config import GEMINI_API_KEY, GEMINI_MODEL

client = genai.Client(api_key=GEMINI_API_KEY)


def evaluate_answer(question, answer, role):

    if not answer or not answer.strip():
        raise ValueError("Answer cannot be empty.")

    prompt = f"""
    You are an experienced technical interviewer.

    Candidate Role: {role}
    Interview Question: {question}
    Candidate Answer: {answer}

    Evaluate the candidate's answer.

    Return ONLY valid JSON in this format:

    {{
        "score": 0,
        "rating": "Good",
        "strengths": ["Strength 1", "Strength 2"],
        "improvements": ["Improvement 1", "Improvement 2"],
        "feedback": "Detailed feedback",
        "sample_answer": "A better example answer"
    }}

    Rules:
    - Score must be between 0 and 10.
    - Evaluate technical correctness and clarity.
    - Be constructive and encouraging.
    - Do not give full marks for incorrect answers.
    - Return JSON only, without Markdown.
    """

    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt
            )

            result_text = response.text.strip()

            if result_text.startswith("```"):
                result_text = result_text.replace("```json", "")
                result_text = result_text.replace("```", "").strip()

            result = json.loads(result_text)

            required_fields = [
                "score",
                "rating",
                "strengths",
                "improvements",
                "feedback",
                "sample_answer"
            ]

            for field in required_fields:
                if field not in result:
                    raise ValueError(f"Missing evaluation field: {field}")

            result["score"] = max(
                0, min(10, float(result["score"]))
            )

            return result

        except Exception as error:
            if attempt < 2:
                print(
                    f"\nGemini temporarily unavailable. "
                    f"Retrying ({attempt + 1}/3)..."
                )
                time.sleep(3 * (attempt + 1))
            else:
                raise RuntimeError(
                    f"Answer evaluation failed after 3 attempts: {error}"
                ) from error
