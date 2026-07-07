"""
database/db.py

SQLite persistence layer for the AI Interview Assistant.

Provides schema initialization and CRUD helper functions for three
tables:
    - interviews: one row per interview session (role, difficulty, etc.)
    - answers:    one row per question/answer/feedback within a session
    - history:    one row per completed session's final report

All functions open a short-lived connection per call, which is simple
and safe for a single-user Streamlit app.
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator, Optional

from config import DB_DIR, DB_PATH


class DatabaseError(Exception):
    """Raised when a database operation fails unexpectedly."""


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """
    Context manager that yields a SQLite connection with row access by
    column name, committing on success and rolling back on error.
    """
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        raise DatabaseError(f"Database operation failed: {exc}") from exc
    finally:
        conn.close()


def init_db() -> None:
    """Create the database and required tables if they do not exist."""
    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS interviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                role TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                interview_type TEXT NOT NULL,
                num_questions INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'in_progress'
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS answers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interview_id INTEGER NOT NULL,
                question_index INTEGER NOT NULL,
                question TEXT NOT NULL,
                category TEXT,
                focus_area TEXT,
                answer TEXT,
                feedback TEXT,
                scores TEXT,
                overall_score INTEGER,
                strengths TEXT,
                weaknesses TEXT,
                improvement_suggestions TEXT,
                FOREIGN KEY (interview_id) REFERENCES interviews (id)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interview_id INTEGER NOT NULL UNIQUE,
                completed_at TEXT NOT NULL,
                role TEXT NOT NULL,
                difficulty TEXT NOT NULL,
                interview_type TEXT NOT NULL,
                total_score INTEGER,
                overall_summary TEXT,
                strengths TEXT,
                weaknesses TEXT,
                improvement_plan TEXT,
                recommended_next_steps TEXT,
                FOREIGN KEY (interview_id) REFERENCES interviews (id)
            )
            """
        )


# ---------------------------------------------------------------------------
# Interviews
# ---------------------------------------------------------------------------
def create_interview(
    created_at: str,
    role: str,
    difficulty: str,
    interview_type: str,
    num_questions: int,
) -> int:
    """Insert a new interview session and return its generated id."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO interviews
                (created_at, role, difficulty, interview_type, num_questions, status)
            VALUES (?, ?, ?, ?, ?, 'in_progress')
            """,
            (created_at, role, difficulty, interview_type, num_questions),
        )
        return int(cursor.lastrowid)


def update_interview_status(interview_id: int, status: str) -> None:
    """Update the status of an interview (e.g. 'in_progress', 'completed')."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE interviews SET status = ? WHERE id = ?",
            (status, interview_id),
        )


def get_interview(interview_id: int) -> Optional[sqlite3.Row]:
    """Fetch a single interview row by id."""
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT * FROM interviews WHERE id = ?", (interview_id,)
        )
        return cursor.fetchone()


# ---------------------------------------------------------------------------
# Answers
# ---------------------------------------------------------------------------
def save_answer(
    interview_id: int,
    question_index: int,
    question: str,
    category: str,
    focus_area: str,
    answer: str,
    feedback: str,
    scores: dict[str, Any],
    overall_score: int,
    strengths: list[str],
    weaknesses: list[str],
    improvement_suggestions: list[str],
) -> None:
    """
    Insert or update the stored answer/feedback for a given question
    within an interview session.
    """
    with get_connection() as conn:
        existing = conn.execute(
            """
            SELECT id FROM answers
            WHERE interview_id = ? AND question_index = ?
            """,
            (interview_id, question_index),
        ).fetchone()

        payload = (
            question,
            category,
            focus_area,
            answer,
            feedback,
            json.dumps(scores),
            overall_score,
            json.dumps(strengths),
            json.dumps(weaknesses),
            json.dumps(improvement_suggestions),
        )

        if existing:
            conn.execute(
                """
                UPDATE answers
                SET question = ?, category = ?, focus_area = ?, answer = ?,
                    feedback = ?, scores = ?, overall_score = ?,
                    strengths = ?, weaknesses = ?, improvement_suggestions = ?
                WHERE id = ?
                """,
                payload + (existing["id"],),
            )
        else:
            conn.execute(
                """
                INSERT INTO answers
                    (interview_id, question_index, question, category,
                     focus_area, answer, feedback, scores, overall_score,
                     strengths, weaknesses, improvement_suggestions)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (interview_id, question_index) + payload,
            )


def get_answers_for_interview(interview_id: int) -> list[sqlite3.Row]:
    """Return all stored answers for an interview, ordered by question index."""
    with get_connection() as conn:
        cursor = conn.execute(
            """
            SELECT * FROM answers
            WHERE interview_id = ?
            ORDER BY question_index ASC
            """,
            (interview_id,),
        )
        return cursor.fetchall()


# ---------------------------------------------------------------------------
# History
# ---------------------------------------------------------------------------
def save_history(
    interview_id: int,
    completed_at: str,
    role: str,
    difficulty: str,
    interview_type: str,
    total_score: int,
    overall_summary: str,
    strengths: list[str],
    weaknesses: list[str],
    improvement_plan: list[str],
    recommended_next_steps: list[str],
) -> None:
    """Insert the final report for a completed interview into history."""
    with get_connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO history
                (id, interview_id, completed_at, role, difficulty, interview_type,
                 total_score, overall_summary, strengths, weaknesses,
                 improvement_plan, recommended_next_steps)
            VALUES (
                (SELECT id FROM history WHERE interview_id = ?),
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            (
                interview_id,
                interview_id,
                completed_at,
                role,
                difficulty,
                interview_type,
                total_score,
                overall_summary,
                json.dumps(strengths),
                json.dumps(weaknesses),
                json.dumps(improvement_plan),
                json.dumps(recommended_next_steps),
            ),
        )


def get_all_history() -> list[sqlite3.Row]:
    """Return all completed interview reports, most recent first."""
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT * FROM history ORDER BY completed_at DESC"
        )
        return cursor.fetchall()


def get_history_by_interview_id(interview_id: int) -> Optional[sqlite3.Row]:
    """Return the history/report row for a specific interview, if any."""
    with get_connection() as conn:
        cursor = conn.execute(
            "SELECT * FROM history WHERE interview_id = ?", (interview_id,)
        )
        return cursor.fetchone()
