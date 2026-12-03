import sqlite3

from backend.ai_evaluator import evaluate_answer
from backend.database import (
    complete_interview_session,
    create_interview_session,
    initialize_database,
    save_evaluation,
    save_interview_answer,
)
from backend.questions import get_questions, get_roles

_DATABASE_ERRORS = (sqlite3.Error, OSError, ValueError)
_INITIALIZATION_ERRORS = (sqlite3.Error, OSError)


def display_evaluation(result):

    print("\n========== AI FEEDBACK ==========")

    print(f"\nScore: {result['score']}/10")
    print(f"Rating: {result['rating']}")

    print("\nStrengths:")
    for item in result["strengths"]:
        print(f"- {item}")

    print("\nAreas to Improve:")
    for item in result["improvements"]:
        print(f"- {item}")

    print("\nDetailed Feedback:")
    print(result["feedback"])

    print("\nSample Improved Answer:")
    print(result["sample_answer"])

    print("\n=================================")


def _run_interview():
    try:
        initialize_database()
    except _INITIALIZATION_ERRORS:
        print(
            "\nDatabase initialization failed. Please check that the data directory is writable and try again."
        )
        return

    roles = get_roles()

    print("\nAvailable Interview Roles:")
    for index, role in enumerate(roles, start=1):
        print(f"{index}. {role}")

    try:
        choice = int(input("\nSelect your role: "))
    except ValueError:
        print("Please enter a valid number.")
        return

    if choice < 1 or choice > len(roles):
        print("Invalid role selection.")
        return

    selected_role = roles[choice - 1]
    questions = get_questions(selected_role)

    try:
        session_id = create_interview_session(selected_role)
    except _DATABASE_ERRORS:
        print("\nCould not start an interview session. Please try again.")
        return

    print(f"\nStarting {selected_role} Interview")
    print("Answer all five questions.\n")

    total_score = 0

    for index, question in enumerate(questions, start=1):
        print(f"\nQuestion {index}: {question}")

        answer = input("\nYour Answer: ").strip()

        if not answer:
            print("Answer cannot be empty. Skipping evaluation.")
            continue

        try:
            answer_id = save_interview_answer(
                session_id, index, question, answer
            )
        except _DATABASE_ERRORS:
            print("\nCould not save your answer for this question. Skipping it.")
            continue

        print("\nEvaluating your answer...")

        try:
            result = evaluate_answer(question, answer, selected_role)
        except (RuntimeError, ValueError):
            print(
                "\nEvaluation failed for this question. Your saved answer will be kept."
            )
            continue

        try:
            save_evaluation(answer_id, result)
        except _DATABASE_ERRORS:
            print(
                "\nThe evaluation could not be saved for this question. Its score will not be added."
            )
            continue

        display_evaluation(result)
        total_score += result["score"]

    try:
        complete_interview_session(session_id)
    except _DATABASE_ERRORS:
        print("\nThe interview session could not be marked as completed.")

    print("\n========== INTERVIEW SUMMARY ==========")
    print(f"Role: {selected_role}")
    print(f"Total Score: {total_score}/50")
    print("Thank you for using InterviewAce!")
    print("=======================================")


def start_interview():

    print("\n=================================")
    print("       INTERVIEWACE")
    print(" Practise Before the Real Interview")
    print("=================================")

    try:
        _run_interview()
    except KeyboardInterrupt:
        print("\nInterview cancelled.")


if __name__ == "__main__":
    start_interview()
