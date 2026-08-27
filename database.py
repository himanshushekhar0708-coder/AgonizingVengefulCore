"""SQLite storage and seed data for the NEET UG practice bot."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


DATABASE_PATH = Path(__file__).with_name("neet_practice.db")

SAMPLE_QUESTIONS = [
    {
        "subject": "Physics",
        "question": "A body moving with uniform acceleration has its velocity changed from 10 m/s to 30 m/s in 5 s. What is its acceleration?",
        "options": ["2 m/s²", "4 m/s²", "5 m/s²", "8 m/s²"],
        "correct_option": 1,
        "explanation": "Using a = (v − u) / t = (30 − 10) / 5 = 4 m/s².",
    },
    {
        "subject": "Physics",
        "question": "What is the SI unit of electric charge?",
        "options": ["Volt", "Ohm", "Coulomb", "Ampere"],
        "correct_option": 2,
        "explanation": "Electric charge is measured in coulombs (C).",
    },
    {
        "subject": "Physics",
        "question": "The kinetic energy of an object is proportional to which power of its velocity?",
        "options": ["First power", "Second power", "Third power", "Square root"],
        "correct_option": 1,
        "explanation": "Kinetic energy is KE = ½mv², so it is proportional to v².",
    },
    {
        "subject": "Chemistry",
        "question": "What is the pH of a neutral solution at 25°C?",
        "options": ["0", "5", "7", "14"],
        "correct_option": 2,
        "explanation": "At 25°C, a neutral solution has equal H⁺ and OH⁻ concentrations and a pH of 7.",
    },
    {
        "subject": "Chemistry",
        "question": "Which gas is released when an acid reacts with a metal carbonate?",
        "options": ["Oxygen", "Hydrogen", "Carbon dioxide", "Nitrogen"],
        "correct_option": 2,
        "explanation": "Acid + metal carbonate produces salt, water, and carbon dioxide.",
    },
    {
        "subject": "Chemistry",
        "question": "The atomic number of an element represents the number of:",
        "options": ["Neutrons", "Protons", "Nucleons", "Isotopes"],
        "correct_option": 1,
        "explanation": "The atomic number is the number of protons in the nucleus.",
    },
    {
        "subject": "Biology",
        "question": "Which organelle is known as the powerhouse of the cell?",
        "options": ["Nucleus", "Ribosome", "Mitochondrion", "Golgi apparatus"],
        "correct_option": 2,
        "explanation": "Mitochondria produce most of the cell's ATP through cellular respiration.",
    },
    {
        "subject": "Biology",
        "question": "What is the basic unit of heredity?",
        "options": ["Cell", "Gene", "Tissue", "Chromosome"],
        "correct_option": 1,
        "explanation": "A gene is the basic unit of heredity and carries information for a trait.",
    },
    {
        "subject": "Biology",
        "question": "Which pigment gives plants their green colour?",
        "options": ["Carotene", "Xanthophyll", "Chlorophyll", "Anthocyanin"],
        "correct_option": 2,
        "explanation": "Chlorophyll absorbs light for photosynthesis and reflects green light.",
    },
    {
        "subject": "Biology",
        "question": "In which part of the human respiratory system does gas exchange occur?",
        "options": ["Trachea", "Bronchi", "Alveoli", "Diaphragm"],
        "correct_option": 2,
        "explanation": "Tiny air sacs called alveoli provide the surface for oxygen and carbon dioxide exchange.",
    },
]


class QuestionDatabase:
    """Small repository around SQLite for the practice questions."""

    def __init__(self, path: Path = DATABASE_PATH) -> None:
        self.path = path

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    question TEXT NOT NULL,
                    option_a TEXT NOT NULL,
                    option_b TEXT NOT NULL,
                    option_c TEXT NOT NULL,
                    option_d TEXT NOT NULL,
                    correct_option INTEGER NOT NULL CHECK (correct_option BETWEEN 0 AND 3),
                    explanation TEXT NOT NULL,
                    topic TEXT,
                    difficulty TEXT,
                    source TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1
                )
                """
            )
            self._ensure_future_ready_columns(connection)
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_questions_subject_active_id
                ON questions (subject, is_active, id)
                """
            )
            question_count = connection.execute(
                "SELECT COUNT(*) FROM questions WHERE is_active = 1"
            ).fetchone()[0]
            if question_count == 0:
                connection.executemany(
                    """
                    INSERT INTO questions (
                        subject, question, option_a, option_b, option_c, option_d,
                        correct_option, explanation
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            item["subject"],
                            item["question"],
                            *item["options"],
                            item["correct_option"],
                            item["explanation"],
                        )
                        for item in SAMPLE_QUESTIONS
                    ],
                )

    def get_random_question(
        self,
        subject: str,
        excluded_ids: set[int] | None = None,
    ) -> dict[str, Any] | None:
        """Return a random active question not present in excluded_ids.

        The query first randomizes only question IDs, then loads one complete
        question. This keeps the question corpus in SQLite rather than in
        application memory and avoids SQLite's bound-parameter limit when a
        user has attempted many questions.
        """
        excluded = excluded_ids or set()
        with self._connect() as connection:
            candidate_ids = connection.execute(
                """
                SELECT id
                FROM questions
                WHERE subject = ? AND is_active = 1
                ORDER BY RANDOM()
                """,
                (subject,),
            ).fetchall()
            candidate_id = next(
                (row["id"] for row in candidate_ids if row["id"] not in excluded),
                None,
            )
            if candidate_id is None:
                return None

            row = connection.execute(
                """
                SELECT id, subject, question, option_a, option_b, option_c, option_d,
                       correct_option, explanation
                FROM questions
                WHERE id = ? AND is_active = 1
                """,
                (candidate_id,),
            ).fetchone()

        if row is None:
            return None

        return {
            "id": row["id"],
            "subject": row["subject"],
            "question": row["question"],
            "options": [row["option_a"], row["option_b"], row["option_c"], row["option_d"]],
            "correct_option": row["correct_option"],
            "explanation": row["explanation"],
        }

    @staticmethod
    def _ensure_future_ready_columns(connection: sqlite3.Connection) -> None:
        """Add optional catalog fields when opening an older local database."""
        existing_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(questions)").fetchall()
        }
        optional_columns = {
            "topic": "TEXT",
            "difficulty": "TEXT",
            "source": "TEXT",
            "is_active": "INTEGER NOT NULL DEFAULT 1",
        }
        for column, definition in optional_columns.items():
            if column not in existing_columns:
                connection.execute(
                    f"ALTER TABLE questions ADD COLUMN {column} {definition}"
                )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection
