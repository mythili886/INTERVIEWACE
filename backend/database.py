
import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

# Database location: INTERVIEWACE/data/interviewace.db
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "interviewace.db"


@contextmanager
def get_connection():
    """Create, manage, and safely close a SQLite connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
def initialize_database():
    """Create the required database tables if they do not exist."""
    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS interview_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT,
                total_score REAL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'in_progress'
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS interview_answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                question_number INTEGER NOT NULL,
                question TEXT NOT NULL,
                candidate_answer TEXT,
                score REAL,
                rating TEXT,
                strengths TEXT,
                improvements TEXT,
                feedback TEXT,
                sample_answer TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id)
                    REFERENCES interview_sessions(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_answers_session_id
            ON interview_answers(session_id)
        """)


def create_interview_session(role):
    """Create a new interview session and return its ID."""
    if not role or not role.strip():
        raise ValueError("Role cannot be empty.")

    started_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO interview_sessions (role, started_at)
            VALUES (?, ?)
            """,
            (role.strip(), started_at)
        )
        return cursor.lastrowid


def save_interview_answer(session_id, question_number, question, answer):
    """Save a candidate's answer before AI evaluation."""
    created_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO interview_answers (
                session_id, question_number, question,
                candidate_answer, created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, question_number, question, answer, created_at)
        )
        return cursor.lastrowid


def save_evaluation(answer_id, evaluation):
    """Save the AI evaluation for an already stored answer."""
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE interview_answers
            SET score = ?,
                rating = ?,
                strengths = ?,
                improvements = ?,
                feedback = ?,
                sample_answer = ?
            WHERE id = ?
            """,
            (
                evaluation.get("score"),
                evaluation.get("rating"),
                json.dumps(evaluation.get("strengths", [])),
                json.dumps(evaluation.get("improvements", [])),
                evaluation.get("feedback"),
                evaluation.get("sample_answer"),
                answer_id
            )
        )

        if cursor.rowcount == 0:
            raise ValueError(f"Answer ID {answer_id} was not found.")


def complete_interview_session(session_id):
    """Mark an interview as completed and calculate its total score."""
    completed_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        result = connection.execute(
            """
            SELECT AVG(score)
            FROM interview_answers
            WHERE session_id = ? AND score IS NOT NULL
            """,
            (session_id,)
        ).fetchone()

        total_score = result[0] or 0.0

        cursor = connection.execute(
            """
            UPDATE interview_sessions
            SET total_score = ?,
                completed_at = ?,
                status = 'completed'
            WHERE id = ?
            """,
            (total_score, completed_at, session_id)
        )

        if cursor.rowcount == 0:
            raise ValueError(f"Session ID {session_id} was not found.")

        return total_score


def get_interview_history(limit=20):
    """Return the latest interview sessions."""
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM interview_sessions
            ORDER BY started_at DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

        return [dict(row) for row in rows]


def get_interview_details(session_id):
    """Return one session and all its saved answers."""
    with get_connection() as connection:
        session = connection.execute(
            """
            SELECT *
            FROM interview_sessions
            WHERE id = ?
            """,
            (session_id,)
        ).fetchone()

        if session is None:
            return None

        answers = connection.execute(
            """
            SELECT *
            FROM interview_answers
            WHERE session_id = ?
            ORDER BY question_number
            """,
            (session_id,)
        ).fetchall()

        answer_list = []

        for row in answers:
            answer = dict(row)

            answer["strengths"] = (
                json.loads(answer["strengths"])
                if answer["strengths"] else []
            )
            answer["improvements"] = (
                json.loads(answer["improvements"])
                if answer["improvements"] else []
            )

            answer_list.append(answer)

        return {
            "session": dict(session),
            "answers": answer_list
        }


if __name__ == "__main__":
    initialize_database()
    print("SQLite database initialized successfully!")
    print(f"Database location: {DB_PATH}")
