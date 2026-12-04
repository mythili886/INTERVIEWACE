from backend.questions import get_interview_questions, get_roles
from backend.ai_evaluator import evaluate_answer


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


def start_interview():

    print("\n=================================")
    print("       INTERVIEWACE")
    print(" Practise Before the Real Interview")
    print("=================================")

    roles = get_roles()

    print("\nAvailable Interview Roles:")

    for index, role in enumerate(roles, start=1):
        print(f"{index}. {role}")

    try:
        choice = int(input("\nSelect your role: "))

        if choice < 1 or choice > len(roles):
            print("Invalid role selection.")
            return

        selected_role = roles[choice - 1]

        questions, question_source, question_warning = get_interview_questions(
            role=selected_role,
            difficulty="Intermediate",
            count=5,
            mode="CLI Practice",
            experience_level="Intermediate",
        )
        if question_source == "question_bank_fallback" and question_warning:
            print(question_warning)

        print(f"\nStarting {selected_role} Interview")
        print("Answer all five questions.\n")

        total_score = 0

        for index, question in enumerate(questions, start=1):

            print(f"\nQuestion {index}: {question}")

            answer = input("\nYour Answer: ").strip()

            if not answer:
                print("Answer cannot be empty. Skipping evaluation.")
                continue

            print("\nEvaluating your answer...")

            try:
                result = evaluate_answer(
                    question,
                    answer,
                    selected_role
                )

                display_evaluation(result)

                total_score += result["score"]

            except Exception as error:
                print(f"\nError: {error}")

        print("\n========== INTERVIEW SUMMARY ==========")
        print(f"Role: {selected_role}")
        print(f"Total Score: {total_score}/50")
        print("Thank you for using InterviewAce!")
        print("=======================================")

    except ValueError:
        print("Please enter a valid number.")

    except KeyboardInterrupt:
        print("\nInterview cancelled.")


if __name__ == "__main__":
    start_interview()
