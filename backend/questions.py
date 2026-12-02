
QUESTION_BANK = {
    "Python Developer": {
        "Easy": [
            "What is Python?",
            "What are Python's main features?",
            "What is a list in Python?",
            "What is a tuple?",
            "What is indentation in Python?"
        ],
        "Medium": [
            "What is the difference between a list and a tuple?",
            "Explain inheritance in Python.",
            "What is the difference between == and is?",
            "What are Python decorators?",
            "Explain exception handling in Python."
        ],
        "Hard": [
            "Explain Python generators and their advantages.",
            "What is a memory leak and how can it be avoided in Python?",
            "Explain multithreading and multiprocessing.",
            "What are Python metaclasses?",
            "How does Python manage memory?"
        ]
    },
    "Java Developer": {
        "Easy": [
            "What is Java?",
            "What are the main features of Java?",
            "What is a class in Java?",
            "What is an object?",
            "What is a constructor?"
        ],
        "Medium": [
            "What is the difference between JDK, JRE and JVM?",
            "Explain inheritance in Java.",
            "What is method overloading and overriding?",
            "What is an interface?",
            "Explain exception handling in Java."
        ],
        "Hard": [
            "Explain multithreading in Java.",
            "What is the Java garbage collection process?",
            "Explain synchronization in Java.",
            "What are Java streams?",
            "Explain the working of ConcurrentHashMap."
        ]
    },
    "Web Developer": {
        "Easy": [
            "What is HTML?",
            "What is CSS?",
            "What is JavaScript?",
            "What is a website?",
            "What is a hyperlink?"
        ],
        "Medium": [
            "What is the difference between HTML and HTML5?",
            "Explain the difference between frontend and backend.",
            "What is an API?",
            "What is responsive web design?",
            "Explain CSS Flexbox."
        ],
        "Hard": [
            "Explain the working of the DOM.",
            "What is the difference between REST and GraphQL?",
            "Explain browser rendering.",
            "What is asynchronous JavaScript?",
            "Explain web security and CORS."
        ]
    },
    "Data Analyst": {
        "Easy": [
            "What is data analysis?",
            "What is data?",
            "What is Excel?",
            "What is SQL?",
            "What is a database?"
        ],
        "Medium": [
            "What is the difference between mean, median and mode?",
            "What is data cleaning?",
            "Explain primary and foreign keys.",
            "What is data visualization?",
            "What is the difference between WHERE and HAVING?"
        ],
        "Hard": [
            "Explain normalization in databases.",
            "What are window functions in SQL?",
            "How do you handle missing data?",
            "Explain hypothesis testing.",
            "How would you analyze a large dataset?"
        ]
    }
}


MOCK_INTERVIEW_QUESTIONS = {
    "Python Developer": [
        "Tell me about yourself and your Python experience.",
        "What is the difference between a list and a tuple?",
        "Explain object-oriented programming in Python.",
        "How do you handle exceptions in Python?",
        "Describe a Python project you have worked on."
    ],
    "Java Developer": [
        "Tell me about yourself and your Java experience.",
        "Explain the main features of Java.",
        "What is the difference between JDK, JRE and JVM?",
        "Explain method overloading and overriding.",
        "Describe a Java project you have worked on."
    ],
    "Web Developer": [
        "Tell me about yourself and your web development experience.",
        "Explain the difference between HTML, CSS and JavaScript.",
        "What is the difference between frontend and backend?",
        "What is an API and why is it used?",
        "Describe a web development project you have worked on."
    ],
    "Data Analyst": [
        "Tell me about yourself and your data analysis experience.",
        "What is the difference between structured and unstructured data?",
        "Explain SQL joins.",
        "How do you clean a dataset?",
        "Describe a data analysis project you have worked on."
    ]
}


def get_roles():
    return list(QUESTION_BANK.keys())


def get_questions(role, difficulty="Medium", count=5):
    if role not in QUESTION_BANK:
        raise ValueError(f"Invalid role: {role}")

    if difficulty not in QUESTION_BANK[role]:
        raise ValueError(f"Invalid difficulty: {difficulty}")

    return QUESTION_BANK[role][difficulty][:count]


def get_mock_questions(role):
    if role not in MOCK_INTERVIEW_QUESTIONS:
        raise ValueError(f"Invalid role: {role}")

    return MOCK_INTERVIEW_QUESTIONS[role]
