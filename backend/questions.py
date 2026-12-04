from backend.ai_evaluator import generate_questions as ai_generate_questions

QUESTION_BANK = {
    "Python Developer": {
        "Easy": [
            "What is Python and what makes it dynamically typed?",
            "What are Python's main features?",
            "What is a list in Python?",
            "What is a tuple and when would you use one?",
            "What is indentation in Python and why is it enforced?",
            "What is the difference between a dictionary and a set in Python?",
            "How do functions and return statements work in Python?",
            "What are *args and **kwargs in Python?",
            "How does string slicing work in Python?",
            "What is PEP 8 and why does code style matter?",
        ],
        "Medium": [
            "What is the difference between a list and a tuple?",
            "Explain inheritance and method resolution order in Python.",
            "What is the difference between == and is?",
            "What are Python decorators and how do they work?",
            "Explain exception handling in Python using try, except, else, and finally.",
            "What are list comprehensions and generator expressions?",
            "Explain shallow copy vs deep copy in Python.",
            "How do context managers and the 'with' statement work?",
            "What is a virtual environment and why do Python projects use it?",
            "How do lambda, map, and filter work in Python?",
        ],
        "Hard": [
            "Explain Python generators, yield, and their memory advantages.",
            "What is a memory leak and how can it be avoided in Python?",
            "Explain multithreading, multiprocessing, and the Global Interpreter Lock (GIL).",
            "What are Python metaclasses and when are they useful?",
            "How does Python manage memory with reference counting and garbage collection?",
            "Explain asyncio, coroutines, and event loops in Python.",
            "How do descriptors work under the hood in Python?",
            "What are __slots__ and how do they impact memory and attribute lookup?",
            "How would you profile and optimize a slow Python data-processing pipeline?",
            "Explain thread safety and synchronization primitives in Python.",
        ],
    },
    "Java Developer": {
        "Easy": [
            "What is Java and why is it considered platform-independent?",
            "What are the main features of Java?",
            "What is a class in Java?",
            "What is an object and how is it instantiated?",
            "What is a constructor and what are its types?",
            "What is the difference between primitive types and wrapper classes?",
            "What does the static keyword mean in Java?",
            "What is the difference between == and .equals() for Strings?",
            "What are access modifiers in Java?",
            "What is an ArrayList and how does it differ from an array?",
        ],
        "Medium": [
            "What is the difference between JDK, JRE, and JVM?",
            "Explain inheritance and polymorphism in Java.",
            "What is method overloading vs method overriding?",
            "What is an interface vs an abstract class?",
            "Explain checked vs unchecked exceptions in Java.",
            "How does HashMap work internally in Java?",
            "What is the final, finally, and finalize difference?",
            "Explain the Java Collections Framework hierarchy.",
            "What is immutability in Java and how do you create an immutable class?",
            "Explain dependency injection and why it is used in Java frameworks.",
        ],
        "Hard": [
            "Explain multithreading and the ExecutorService framework in Java.",
            "How does the Java garbage collection process work?",
            "Explain synchronization, volatile, and locks in Java concurrency.",
            "What are Java Streams and how do intermediate vs terminal operations work?",
            "Explain the internal working of ConcurrentHashMap.",
            "What is the Java Memory Model (JMM) and happens-before relationship?",
            "How do CompletableFuture and reactive pipelines handle async tasks?",
            "Explain classloaders and bytecode execution in the JVM.",
            "How would you diagnose and fix a memory leak or deadlock in a Java service?",
            "Compare microservices communication patterns in Spring Boot.",
        ],
    },
    "Web Developer": {
        "Easy": [
            "What is HTML and what are semantic HTML tags?",
            "What is CSS and how does the box model work?",
            "What is JavaScript and where does it run?",
            "What happens when you enter a URL into a browser?",
            "What is the difference between block and inline elements?",
            "What are HTTP methods like GET, POST, PUT, and DELETE?",
            "What is the difference between let, const, and var in JavaScript?",
            "What is an HTML form and how is form validation handled?",
            "What is localStorage vs sessionStorage vs cookies?",
            "What is the purpose of alt attributes and web accessibility (a11y)?",
        ],
        "Medium": [
            "What is the difference between HTML and HTML5?",
            "Explain the difference between frontend and backend responsibilities.",
            "What is a REST API and how do status codes work?",
            "What is responsive web design and how do media queries work?",
            "Explain CSS Flexbox vs CSS Grid.",
            "What are closures and hoisting in JavaScript?",
            "Explain the difference between synchronous and asynchronous requests.",
            "What is state management in modern frontend applications?",
            "How do you optimize website loading performance?",
            "Explain SQL vs NoSQL databases for web backends.",
        ],
        "Hard": [
            "Explain how the DOM and Virtual DOM work during updates.",
            "What is the difference between REST and GraphQL?",
            "Explain the browser critical rendering path, reflow, and repaint.",
            "Explain the JavaScript event loop, microtasks, promises, and async/await.",
            "Explain common web security vulnerabilities (XSS, CSRF) and CORS.",
            "How do JWT authentication and OAuth 2.0 flows work?",
            "Compare Server-Side Rendering (SSR), Static Site Generation (SSG), and CSR.",
            "How would you design caching headers and CDN strategy for a web app?",
            "How do WebSockets differ from HTTP polling and Server-Sent Events?",
            "How do you debug and prevent race conditions in frontend data fetching?",
        ],
    },
    "Data Analyst": {
        "Easy": [
            "What is data analysis and what are its main stages?",
            "What is the difference between structured and unstructured data?",
            "What Excel functions are most useful for summarizing data?",
            "What is SQL and why is it essential for data analysts?",
            "What is a relational database and what is a table?",
            "What is the difference between COUNT(*) and COUNT(column)?",
            "What chart types work best for trends vs distributions?",
            "What is a CSV file and what challenges occur when importing it?",
            "What is the difference between INNER JOIN and LEFT JOIN?",
            "What is an outlier in a dataset?",
        ],
        "Medium": [
            "What is the difference between mean, median, and mode, and when is median preferred?",
            "What steps do you follow during data cleaning?",
            "Explain primary keys and foreign keys.",
            "How do you choose effective data visualizations for stakeholders?",
            "What is the difference between WHERE and HAVING in SQL?",
            "Explain GROUP BY and aggregate functions with an example.",
            "What is correlation vs causation?",
            "How do you merge and reshape datasets in pandas?",
            "What are KPIs and how do you define metrics for a business question?",
            "Explain the difference between UNION and UNION ALL.",
        ],
        "Hard": [
            "Explain database normalization (1NF, 2NF, 3NF) and when to denormalize.",
            "What are window functions in SQL (ROW_NUMBER, RANK, LAG) and how are they used?",
            "How do you handle missing data and choose between imputation or dropping rows?",
            "Explain hypothesis testing, p-values, and A/B test pitfalls.",
            "How would you optimize a slow SQL query on a multi-million-row table?",
            "Explain cohort analysis and customer retention measurement.",
            "How do you detect and handle skewed distributions or data leakage?",
            "Walk through how you would investigate a sudden 15% drop in daily active users.",
            "Explain CTEs vs subqueries vs temporary tables.",
            "How do you validate data quality in an automated reporting pipeline?",
        ],
    },
}


MOCK_INTERVIEW_QUESTIONS = {
    "Python Developer": [
        "Tell me about yourself and your Python experience.",
        "What is the difference between a list and a tuple?",
        "Explain object-oriented programming in Python.",
        "How do you handle exceptions in Python?",
        "Describe a Python project you have worked on.",
    ],
    "Java Developer": [
        "Tell me about yourself and your Java experience.",
        "Explain the main features of Java.",
        "What is the difference between JDK, JRE and JVM?",
        "Explain method overloading and overriding.",
        "Describe a Java project you have worked on.",
    ],
    "Web Developer": [
        "Tell me about yourself and your web development experience.",
        "Explain the difference between HTML, CSS and JavaScript.",
        "What is the difference between frontend and backend?",
        "What is an API and why is it used?",
        "Describe a web development project you have worked on.",
    ],
    "Data Analyst": [
        "Tell me about yourself and your data analysis experience.",
        "What is the difference between structured and unstructured data?",
        "Explain SQL joins.",
        "How do you clean a dataset?",
        "Describe a data analysis project you have worked on.",
    ],
}

DIFFICULTY_MAP = {
    "Beginner": "Easy",
    "Intermediate": "Medium",
    "Advanced": "Hard",
    "Easy": "Easy",
    "Medium": "Medium",
    "Hard": "Hard",
}

DISPLAY_DIFFICULTIES = ["Beginner", "Intermediate", "Advanced"]


def normalize_difficulty(difficulty: str) -> str:
    """Map Beginner/Intermediate/Advanced or Easy/Medium/Hard to internal bank keys."""
    if difficulty == "Mixed":
        return "Mixed"
    mapped = DIFFICULTY_MAP.get(difficulty)
    if not mapped:
        raise ValueError(f"Invalid difficulty: {difficulty}")
    return mapped


def get_roles():
    return list(QUESTION_BANK.keys())


def get_difficulties():
    return list(DISPLAY_DIFFICULTIES)


def get_questions(role, difficulty="Medium", count=5):
    if role not in QUESTION_BANK:
        raise ValueError(f"Invalid role: {role}")

    if difficulty == "Mixed":
        combined = (
            QUESTION_BANK[role]["Easy"][:4]
            + QUESTION_BANK[role]["Medium"][:4]
            + QUESTION_BANK[role]["Hard"][:4]
        )
        return combined[:count]

    mapped = normalize_difficulty(difficulty)
    return QUESTION_BANK[role][mapped][:count]


def get_mock_questions(role, difficulty=None, count=5):
    if role not in MOCK_INTERVIEW_QUESTIONS:
        raise ValueError(f"Invalid role: {role}")

    if difficulty is None and count == 5:
        return MOCK_INTERVIEW_QUESTIONS[role]

    base = [MOCK_INTERVIEW_QUESTIONS[role][0]]
    extra_pool = get_questions(role, difficulty or "Intermediate", count=10)
    for q in extra_pool:
        if q not in base:
            base.append(q)
    return base[:count]


def get_interview_questions(
    role: str,
    difficulty: str = "Intermediate",
    count: int = 5,
    resume_text: str = "",
    job_description: str = "",
    use_ai: bool = True,
    mode: str = "Mock Interview",
    experience_level: str = "Intermediate",
    candidate_skills: str = "",
    previous_questions: list[str] | None = None,
    previous_answers: list[str] | None = None,
) -> tuple[list[str], str, str | None]:
    """
    Return (questions, source, warning_message).
    Uses Gemini when requested and available; otherwise falls back cleanly to QUESTION_BANK.
    """
    if role not in QUESTION_BANK:
        raise ValueError(f"Invalid role: {role}")

    normalize_difficulty(difficulty)
    count = max(5, min(10, int(count)))

    if use_ai:
        try:
            questions = ai_generate_questions(
                role=role,
                difficulty=difficulty,
                count=count,
                resume_text=resume_text,
                job_description=job_description,
                mode=mode,
                experience_level=experience_level,
                candidate_skills=candidate_skills,
                previous_questions=previous_questions,
                previous_answers=previous_answers,
            )
            return questions, "gemini", None
        except Exception:
            fallback = get_questions(role, difficulty, count)
            warning = (
                "Gemini could not provide a valid question set. "
                "Curated role questions are being used for this interview."
            )
            return fallback, "question_bank_fallback", warning

    return get_questions(role, difficulty, count), "question_bank", None
