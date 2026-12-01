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
    return list(QUESTION_BANK.keys())


def get_questions(role, count=5):
    if role not in QUESTION_BANK:
        raise ValueError(f"Invalid role: {role}")

    return QUESTION_BANK[role][:count]