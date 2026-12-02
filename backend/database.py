import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

# Database location: INTERVIEWACE/data/interviewace.db
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "interviewace.db"


@contextmanager
def get_connection():
    """Create, manage, and safely close a SQLite connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(DB_PATH, check_same_thread=False)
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


def _ensure_column(connection, table_name, column_name, column_def):
    """Safely add a column to an existing SQLite table if missing."""
    existing = {
        row["name"]
        for row in connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    if column_name not in existing:
        connection.execute(
            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}"
        )


def initialize_database():
    """Create and migrate all required database tables if they do not exist."""
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL DEFAULT '',
                password_hash TEXT NOT NULL,
                target_role TEXT NOT NULL DEFAULT 'Python Developer',
                experience_level TEXT NOT NULL DEFAULT 'Beginner',
                bio TEXT NOT NULL DEFAULT '',
                security_question TEXT NOT NULL DEFAULT '',
                security_answer_hash TEXT NOT NULL DEFAULT '',
                theme TEXT NOT NULL DEFAULT 'light',
                preferred_difficulty TEXT NOT NULL DEFAULT 'Intermediate',
                preferred_question_count INTEGER NOT NULL DEFAULT 5,
                voice_language TEXT NOT NULL DEFAULT 'en-IN',
                tts_enabled INTEGER NOT NULL DEFAULT 1,
                camera_consent INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS user_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS interview_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'Mock Interview',
                difficulty TEXT NOT NULL DEFAULT 'Intermediate',
                question_count INTEGER NOT NULL DEFAULT 5,
                started_at TEXT NOT NULL,
                completed_at TEXT,
                duration_seconds REAL DEFAULT 0,
                total_score REAL DEFAULT 0,
                communication_score REAL,
                status TEXT NOT NULL DEFAULT 'in_progress',
                video_observations TEXT,
                overall_feedback TEXT,
                resume_summary TEXT,
                job_description TEXT,
                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE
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
                verdict TEXT,
                strengths TEXT,
                weaknesses TEXT,
                improvements TEXT,
                feedback TEXT,
                sample_answer TEXT,
                coach_message TEXT,
                answer_mode TEXT NOT NULL DEFAULT 'text',
                audio_duration_seconds REAL DEFAULT 0,
                speech_metrics TEXT,
                is_followup INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id)
                    REFERENCES interview_sessions(id)
                    ON DELETE CASCADE
            )
        """)

        # Migrate pre-existing interview_sessions / interview_answers tables
        _ensure_column(connection, "interview_sessions", "user_id", "INTEGER")
        _ensure_column(connection, "interview_sessions", "mode", "TEXT NOT NULL DEFAULT 'Mock Interview'")
        _ensure_column(connection, "interview_sessions", "difficulty", "TEXT NOT NULL DEFAULT 'Intermediate'")
        _ensure_column(connection, "interview_sessions", "question_count", "INTEGER NOT NULL DEFAULT 5")
        _ensure_column(connection, "interview_sessions", "duration_seconds", "REAL DEFAULT 0")
        _ensure_column(connection, "interview_sessions", "communication_score", "REAL")
        _ensure_column(connection, "interview_sessions", "video_observations", "TEXT")
        _ensure_column(connection, "interview_sessions", "overall_feedback", "TEXT")
        _ensure_column(connection, "interview_sessions", "resume_summary", "TEXT")
        _ensure_column(connection, "interview_sessions", "job_description", "TEXT")

        _ensure_column(connection, "interview_answers", "verdict", "TEXT")
        _ensure_column(connection, "interview_answers", "weaknesses", "TEXT")
        _ensure_column(connection, "interview_answers", "coach_message", "TEXT")
        _ensure_column(connection, "interview_answers", "answer_mode", "TEXT NOT NULL DEFAULT 'text'")
        _ensure_column(connection, "interview_answers", "audio_duration_seconds", "REAL DEFAULT 0")
        _ensure_column(connection, "interview_answers", "speech_metrics", "TEXT")
        _ensure_column(connection, "interview_answers", "is_followup", "INTEGER NOT NULL DEFAULT 0")

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_answers_session_id
            ON interview_answers(session_id)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_sessions_user_id
            ON interview_sessions(user_id)
        """)


# =========================================================
# USER & AUTHENTICATION STORAGE
# =========================================================

def create_user(
    username,
    email,
    password_hash,
    full_name="",
    target_role="Python Developer",
    experience_level="Beginner",
    security_question="",
    security_answer_hash="",
):
    """Insert a new user record and return the user ID."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO users (
                username, email, full_name, password_hash,
                target_role, experience_level, security_question,
                security_answer_hash, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                username.strip().lower(),
                email.strip().lower(),
                full_name.strip(),
                password_hash,
                target_role,
                experience_level,
                security_question.strip(),
                security_answer_hash,
                now,
                now,
            ),
        )
        return cursor.lastrowid


def get_user_by_id(user_id):
    """Fetch a user record by ID."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        return dict(row) if row else None


def get_user_by_email(email):
    """Fetch a user record by normalized email."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()
        return dict(row) if row else None


def get_user_by_username(username):
    """Fetch a user record by normalized username."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip().lower(),),
        ).fetchone()
        return dict(row) if row else None


def update_user_profile(
    user_id,
    full_name=None,
    target_role=None,
    experience_level=None,
    bio=None,
    security_question=None,
    security_answer_hash=None,
):
    """Update editable user profile fields."""
    user = get_user_by_id(user_id)
    if not user:
        raise ValueError("User not found.")

    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE users
            SET full_name = ?,
                target_role = ?,
                experience_level = ?,
                bio = ?,
                security_question = ?,
                security_answer_hash = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                user["full_name"] if full_name is None else full_name.strip(),
                user["target_role"] if target_role is None else target_role,
                user["experience_level"] if experience_level is None else experience_level,
                user["bio"] if bio is None else bio.strip(),
                user["security_question"] if security_question is None else security_question.strip(),
                user["security_answer_hash"] if security_answer_hash is None else security_answer_hash,
                now,
                user_id,
            ),
        )
    return get_user_by_id(user_id)


def update_user_settings(
    user_id,
    theme=None,
    preferred_difficulty=None,
    preferred_question_count=None,
    voice_language=None,
    tts_enabled=None,
    camera_consent=None,
):
    """Update user appearance and interview preferences."""
    user = get_user_by_id(user_id)
    if not user:
        raise ValueError("User not found.")

    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE users
            SET theme = ?,
                preferred_difficulty = ?,
                preferred_question_count = ?,
                voice_language = ?,
                tts_enabled = ?,
                camera_consent = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                user["theme"] if theme is None else theme,
                user["preferred_difficulty"] if preferred_difficulty is None else preferred_difficulty,
                user["preferred_question_count"] if preferred_question_count is None else int(preferred_question_count),
                user["voice_language"] if voice_language is None else voice_language,
                user["tts_enabled"] if tts_enabled is None else int(bool(tts_enabled)),
                user["camera_consent"] if camera_consent is None else int(bool(camera_consent)),
                now,
                user_id,
            ),
        )
    return get_user_by_id(user_id)


def update_user_password(user_id, new_password_hash):
    """Update a user's hashed password."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE users
            SET password_hash = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_password_hash, now, user_id),
        )
        if cursor.rowcount == 0:
            raise ValueError("User not found.")


def save_auth_session(token_hash, user_id, expires_at):
    """Store a hashed session token."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO user_sessions (token_hash, user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?)
            """,
            (token_hash, user_id, now, expires_at),
        )


def get_auth_session(token_hash):
    """Retrieve an active session row by hashed token."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT * FROM user_sessions
            WHERE token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        return dict(row) if row else None


def delete_auth_session(token_hash):
    """Delete a session token on logout."""
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM user_sessions WHERE token_hash = ?",
            (token_hash,),
        )


def save_password_reset_token(user_id, token_hash, expires_at):
    """Store a hashed password reset token."""
    now = datetime.now(timezone.utc).isoformat()
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, used, created_at)
            VALUES (?, ?, ?, 0, ?)
            """,
            (user_id, token_hash, expires_at, now),
        )


def get_valid_password_reset_token(user_id, token_hash):
    """Fetch an unused password reset token for a user."""
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT * FROM password_reset_tokens
            WHERE user_id = ? AND token_hash = ? AND used = 0
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id, token_hash),
        ).fetchone()
        return dict(row) if row else None


def mark_password_reset_token_used(token_id):
    """Mark a password reset token as consumed."""
    with get_connection() as connection:
        connection.execute(
            "UPDATE password_reset_tokens SET used = 1 WHERE id = ?",
            (token_id,),
        )


# =========================================================
# INTERVIEW SESSION & ANSWER STORAGE
# =========================================================

def create_interview_session(
    role,
    user_id=None,
    mode="Mock Interview",
    difficulty="Intermediate",
    question_count=5,
    resume_summary="",
    job_description="",
):
    """Create a new interview session and return its ID."""
    if not role or not role.strip():
        raise ValueError("Role cannot be empty.")

    started_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO interview_sessions (
                user_id, role, mode, difficulty, question_count,
                started_at, resume_summary, job_description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                role.strip(),
                mode,
                difficulty,
                int(question_count),
                started_at,
                resume_summary or "",
                job_description or "",
            ),
        )
        return cursor.lastrowid


def save_interview_answer(
    session_id,
    question_number,
    question,
    answer,
    answer_mode="text",
    audio_duration_seconds=0.0,
    is_followup=False,
):
    """Save a candidate's answer before AI evaluation."""
    created_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO interview_answers (
                session_id, question_number, question,
                candidate_answer, answer_mode, audio_duration_seconds,
                is_followup, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                question_number,
                question,
                answer,
                answer_mode,
                float(audio_duration_seconds or 0.0),
                int(bool(is_followup)),
                created_at,
            ),
        )
        return cursor.lastrowid


def save_evaluation(answer_id, evaluation):
    """Save the AI evaluation and optional speech metrics for an already stored answer."""
    with get_connection() as connection:
        speech_metrics = evaluation.get("speech_metrics")
        cursor = connection.execute(
            """
            UPDATE interview_answers
            SET score = ?,
                rating = ?,
                verdict = ?,
                strengths = ?,
                weaknesses = ?,
                improvements = ?,
                feedback = ?,
                sample_answer = ?,
                coach_message = ?,
                speech_metrics = ?
            WHERE id = ?
            """,
            (
                evaluation.get("score"),
                evaluation.get("rating"),
                evaluation.get("verdict"),
                json.dumps(evaluation.get("strengths", [])),
                json.dumps(evaluation.get("weaknesses", [])),
                json.dumps(evaluation.get("improvements", [])),
                evaluation.get("feedback"),
                evaluation.get("sample_answer"),
                evaluation.get("coach_message"),
                json.dumps(speech_metrics) if speech_metrics is not None else None,
                answer_id,
            ),
        )

        if cursor.rowcount == 0:
            raise ValueError(f"Answer ID {answer_id} was not found.")


def complete_interview_session(
    session_id,
    duration_seconds=None,
    communication_score=None,
    video_observations=None,
    overall_feedback=None,
):
    """Mark an interview as completed and calculate its average technical score."""
    completed_at = datetime.now(timezone.utc).isoformat()

    with get_connection() as connection:
        session_row = connection.execute(
            "SELECT started_at FROM interview_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if session_row is None:
            raise ValueError(f"Session ID {session_id} was not found.")

        result = connection.execute(
            """
            SELECT AVG(score)
            FROM interview_answers
            WHERE session_id = ? AND score IS NOT NULL
            """,
            (session_id,),
        ).fetchone()

        total_score = round(float(result[0] or 0.0), 2)

        if duration_seconds is None:
            try:
                start_dt = datetime.fromisoformat(session_row["started_at"])
                end_dt = datetime.fromisoformat(completed_at)
                duration_seconds = max(0.0, (end_dt - start_dt).total_seconds())
            except Exception:
                duration_seconds = 0.0

        connection.execute(
            """
            UPDATE interview_sessions
            SET total_score = ?,
                completed_at = ?,
                duration_seconds = ?,
                communication_score = ?,
                video_observations = ?,
                overall_feedback = ?,
                status = 'completed'
            WHERE id = ?
            """,
            (
                total_score,
                completed_at,
                round(float(duration_seconds), 1),
                communication_score,
                json.dumps(video_observations) if video_observations is not None else None,
                overall_feedback,
                session_id,
            ),
        )

        return total_score


def get_interview_history(limit=20, user_id=None):
    """Return the latest interview sessions, optionally scoped to one user."""
    with get_connection() as connection:
        if user_id is not None:
            rows = connection.execute(
                """
                SELECT s.*,
                       (SELECT COUNT(*) FROM interview_answers a WHERE a.session_id = s.id) AS answered_count
                FROM interview_sessions s
                WHERE s.user_id = ?
                ORDER BY s.started_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT s.*,
                       (SELECT COUNT(*) FROM interview_answers a WHERE a.session_id = s.id) AS answered_count
                FROM interview_sessions s
                ORDER BY s.started_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        sessions = []
        for row in rows:
            item = dict(row)
            if item.get("video_observations"):
                try:
                    item["video_observations"] = json.loads(item["video_observations"])
                except Exception:
                    pass
            sessions.append(item)
        return sessions


def get_interview_details(session_id, user_id=None):
    """Return one session and all its saved answers (enforcing user ownership when user_id is given)."""
    with get_connection() as connection:
        if user_id is not None:
            session = connection.execute(
                """
                SELECT *
                FROM interview_sessions
                WHERE id = ? AND user_id = ?
                """,
                (session_id, user_id),
            ).fetchone()
        else:
            session = connection.execute(
                """
                SELECT *
                FROM interview_sessions
                WHERE id = ?
                """,
                (session_id,),
            ).fetchone()

        if session is None:
            return None

        session_dict = dict(session)
        if session_dict.get("video_observations"):
            try:
                session_dict["video_observations"] = json.loads(session_dict["video_observations"])
            except Exception:
                session_dict["video_observations"] = {}

        answers = connection.execute(
            """
            SELECT *
            FROM interview_answers
            WHERE session_id = ?
            ORDER BY question_number, id
            """,
            (session_id,),
        ).fetchall()

        answer_list = []
        for row in answers:
            answer = dict(row)
            for list_field in ("strengths", "weaknesses", "improvements"):
                answer[list_field] = (
                    json.loads(answer[list_field])
                    if answer.get(list_field)
                    else []
                )
            if answer.get("speech_metrics"):
                try:
                    answer["speech_metrics"] = json.loads(answer["speech_metrics"])
                except Exception:
                    answer["speech_metrics"] = None
            answer_list.append(answer)

        return {
            "session": session_dict,
            "answers": answer_list,
        }


def delete_interview_session(session_id, user_id):
    """Delete an interview session owned by user_id."""
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM interview_sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        )
        return cursor.rowcount > 0


def get_user_analytics(user_id):
    """Compute aggregated analytics from a user's saved interview sessions."""
    sessions = get_interview_history(limit=200, user_id=user_id)
    completed = [s for s in sessions if s.get("status") == "completed"]
    if not completed:
        return {
            "total_sessions": len(sessions),
            "completed_sessions": 0,
            "average_score": 0.0,
            "best_score": 0.0,
            "average_communication_score": None,
            "total_duration_seconds": 0.0,
            "role_breakdown": {},
            "score_trend": [],
        }

    scores = [float(s.get("total_score") or 0.0) for s in completed]
    comm_scores = [
        float(s["communication_score"])
        for s in completed
        if s.get("communication_score") is not None
    ]
    role_map = {}
    for s in completed:
        r = s["role"]
        role_map.setdefault(r, []).append(float(s.get("total_score") or 0.0))

    role_breakdown = {
        role: round(sum(vals) / len(vals), 2)
        for role, vals in role_map.items()
    }

    trend = [
        {
            "session_id": s["id"],
            "date": s["started_at"][:10],
            "role": s["role"],
            "mode": s.get("mode", "Mock Interview"),
            "score": round(float(s.get("total_score") or 0.0), 2),
            "communication_score": s.get("communication_score"),
        }
        for s in reversed(completed)
    ]

    return {
        "total_sessions": len(sessions),
        "completed_sessions": len(completed),
        "average_score": round(sum(scores) / len(scores), 2),
        "best_score": round(max(scores), 2),
        "average_communication_score": (
            round(sum(comm_scores) / len(comm_scores), 2) if comm_scores else None
        ),
        "total_duration_seconds": round(
            sum(float(s.get("duration_seconds") or 0.0) for s in completed), 1
        ),
        "role_breakdown": role_breakdown,
        "score_trend": trend,
    }


if __name__ == "__main__":
    initialize_database()
    print("SQLite database initialized successfully!")
    print(f"Database location: {DB_PATH}")
