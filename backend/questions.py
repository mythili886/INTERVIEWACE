QUESTION_BANK = {
    "Python Developer": [
        "What is Python and what are its main features?",
        "What is the difference between a list and a tuple?",
        "Explain the concept of inheritance in Python.",
        "What is the difference between == and is?",
        "What are Python decorators?"
    ],

    "Java Developer": [
        "What are the main features of Java?",
        "What is the difference between JDK, JRE and JVM?",
        "Explain inheritance in Java.",
        "What is method overloading and overriding?",
        "What is the difference between an interface and an abstract class?"
    ],

    "Web Developer": [
        "What is the difference between HTML and HTML5?",
        "What is CSS and why is it used?",
        "Explain the difference between frontend and backend.",
        "What is JavaScript?",
        "What is the purpose of an API?"
    ],

    "Data Analyst": [
        "What is data analysis?",
        "What is the difference between structured and unstructured data?",
        "What is SQL?",
        "What is data cleaning?",
        "Explain the difference between mean, median and mode."
    ]
}


def get_roles():
    """Return the supported interview roles in their defined order."""
    return list(QUESTION_BANK.keys())


def _validate_role(role):
    """Return a stripped role name or raise a clear ValueError."""
    if not isinstance(role, str) or not role.strip():
        raise ValueError("Role cannot be empty.")

    cleaned_role = role.strip()

    if cleaned_role not in QUESTION_BANK:
        raise ValueError(f"Invalid role: {role}")

    return cleaned_role


def _validate_count(count):
    """Validate that count is a positive integer (booleans are rejected)."""
    if isinstance(count, bool) or not isinstance(count, int):
        raise ValueError("Question count must be a positive integer.")

    if count < 1:
        raise ValueError("Question count must be at least 1.")

    return count


def get_questions(role, count=5):
    """Return up to `count` questions for a supported interview role.

    Args:
        role: A role present in QUESTION_BANK.
        count: Maximum number of questions to return. Must be a positive
            integer. When more questions are requested than are available,
            all available questions are returned.

    Returns:
        A new list containing the requested questions in their original
        order. The underlying question bank is never exposed or modified.

    Raises:
        ValueError: If the role is unknown/empty or count is invalid.
    """
    cleaned_role = _validate_role(role)
    cleaned_count = _validate_count(count)

    return list(QUESTION_BANK[cleaned_role][:cleaned_count])