"""SQLite storage and seed data for the NEET UG practice bot."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


DATABASE_PATH = Path(__file__).with_name("neet_practice.db")

SAMPLE_QUESTIONS = [
    {
        "subject": "Physics",
        "chapter": "Kinematics",
        "topic": "Uniformly Accelerated Motion",
        "question": "A body moving with uniform acceleration has its velocity changed from 10 m/s to 30 m/s in 5 s. What is its acceleration?",
        "options": ["2 m/s²", "4 m/s²", "5 m/s²", "8 m/s²"],
        "correct_option": 1,
        "explanation": "Using a = (v − u) / t = (30 − 10) / 5 = 4 m/s².",
    },
    {
        "subject": "Physics",
        "chapter": "Electrostatics",
        "topic": "Electric Charge and Its Unit",
        "question": "What is the SI unit of electric charge?",
        "options": ["Volt", "Ohm", "Coulomb", "Ampere"],
        "correct_option": 2,
        "explanation": "Electric charge is measured in coulombs (C).",
    },
    {
        "subject": "Physics",
        "chapter": "Work, Energy and Power",
        "topic": "Kinetic Energy",
        "question": "The kinetic energy of an object is proportional to which power of its velocity?",
        "options": ["First power", "Second power", "Third power", "Square root"],
        "correct_option": 1,
        "explanation": "Kinetic energy is KE = ½mv², so it is proportional to v².",
    },
    {
        "subject": "Chemistry",
        "chapter": "Equilibrium",
        "topic": "pH of Solutions",
        "question": "What is the pH of a neutral solution at 25°C?",
        "options": ["0", "5", "7", "14"],
        "correct_option": 2,
        "explanation": "At 25°C, a neutral solution has equal H⁺ and OH⁻ concentrations and a pH of 7.",
    },
    {
        "subject": "Chemistry",
        "chapter": "Some Basic Principles of Organic Chemistry",
        "topic": "Acid-Carbonate Reaction",
        "question": "Which gas is released when an acid reacts with a metal carbonate?",
        "options": ["Oxygen", "Hydrogen", "Carbon dioxide", "Nitrogen"],
        "correct_option": 2,
        "explanation": "Acid + metal carbonate produces salt, water, and carbon dioxide.",
    },
    {
        "subject": "Chemistry",
        "chapter": "Some Basic Concepts of Chemistry",
        "topic": "Atomic Structure",
        "question": "The atomic number of an element represents the number of:",
        "options": ["Neutrons", "Protons", "Nucleons", "Isotopes"],
        "correct_option": 1,
        "explanation": "The atomic number is the number of protons in the nucleus.",
    },
    {
        "subject": "Biology",
        "chapter": "Cell: The Unit of Life",
        "topic": "Cell Organelles",
        "question": "Which organelle is known as the powerhouse of the cell?",
        "options": ["Nucleus", "Ribosome", "Mitochondrion", "Golgi apparatus"],
        "correct_option": 2,
        "explanation": "Mitochondria produce most of the cell's ATP through cellular respiration.",
    },
    {
        "subject": "Biology",
        "chapter": "Principles of Inheritance and Variation",
        "topic": "Genes and Heredity",
        "question": "What is the basic unit of heredity?",
        "options": ["Cell", "Gene", "Tissue", "Chromosome"],
        "correct_option": 1,
        "explanation": "A gene is the basic unit of heredity and carries information for a trait.",
    },
    {
        "subject": "Biology",
        "chapter": "Plant Physiology",
        "topic": "Photosynthetic Pigments",
        "question": "Which pigment gives plants their green colour?",
        "options": ["Carotene", "Xanthophyll", "Chlorophyll", "Anthocyanin"],
        "correct_option": 2,
        "explanation": "Chlorophyll absorbs light for photosynthesis and reflects green light.",
    },
    {
        "subject": "Biology",
        "chapter": "Human Physiology",
        "topic": "Respiratory System",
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
                    chapter TEXT,
                    topic TEXT,
                    question TEXT NOT NULL,
                    option_a TEXT NOT NULL,
                    option_b TEXT NOT NULL,
                    option_c TEXT NOT NULL,
                    option_d TEXT NOT NULL,
                    correct_option INTEGER NOT NULL CHECK (correct_option BETWEEN 0 AND 3),
                    explanation TEXT NOT NULL,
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
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_questions_custom_filters
                ON questions (subject, chapter, topic, is_active)
                """
            )
            self._backfill_sample_metadata(connection)
            question_count = connection.execute(
                "SELECT COUNT(*) FROM questions WHERE is_active = 1"
            ).fetchone()[0]
            if question_count == 0:
                connection.executemany(
                    """
                    INSERT INTO questions (
                        subject, chapter, topic, question, option_a, option_b,
                        option_c, option_d, correct_option, explanation
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            item["subject"],
                            item["chapter"],
                            item["topic"],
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
                       correct_option, explanation, chapter, topic
                FROM questions
                WHERE id = ? AND is_active = 1
                """,
                (candidate_id,),
            ).fetchone()

        if row is None:
            return None

        return self._row_to_question(row)

    def get_chapters(self, subject: str) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT chapter
                FROM questions
                WHERE subject = ? AND is_active = 1 AND chapter IS NOT NULL
                  AND TRIM(chapter) <> ''
                ORDER BY chapter
                """,
                (subject,),
            ).fetchall()
        return [row["chapter"] for row in rows]

    def get_topics(self, subject: str, chapter: str) -> list[str]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT topic
                FROM questions
                WHERE subject = ? AND chapter = ? AND is_active = 1
                  AND topic IS NOT NULL AND TRIM(topic) <> ''
                ORDER BY topic
                """,
                (subject, chapter),
            ).fetchall()
        return [row["topic"] for row in rows]

    def get_questions_for_test(
        self,
        subject: str,
        chapter: str,
        topics: list[str],
        limit: int,
    ) -> list[dict[str, Any]]:
        """Return a random test-sized sample from the selected catalog slice."""
        if not topics or limit <= 0:
            return []

        placeholders = ", ".join("?" for _ in topics)
        parameters = [subject, chapter, *topics, limit]
        with self._connect() as connection:
            rows = connection.execute(
                f"""
                SELECT id, subject, question, option_a, option_b, option_c, option_d,
                       correct_option, explanation, chapter, topic
                FROM questions
                WHERE subject = ? AND chapter = ? AND is_active = 1
                  AND topic IN ({placeholders})
                ORDER BY RANDOM()
                LIMIT ?
                """,
                parameters,
            ).fetchall()
        return [self._row_to_question(row) for row in rows]

    @staticmethod
    def _ensure_future_ready_columns(connection: sqlite3.Connection) -> None:
        """Add optional catalog fields when opening an older local database."""
        existing_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(questions)").fetchall()
        }
        optional_columns = {
            "chapter": "TEXT",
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

    @staticmethod
    def _backfill_sample_metadata(connection: sqlite3.Connection) -> None:
        """Classify the original sample rows without inserting duplicates."""
        for item in SAMPLE_QUESTIONS:
            connection.execute(
                """
                UPDATE questions
                SET chapter = ?, topic = ?
                WHERE subject = ? AND question = ?
                  AND (chapter IS NULL OR topic IS NULL)
                """,
                (
                    item["chapter"],
                    item["topic"],
                    item["subject"],
                    item["question"],
                ),
            )

    @staticmethod
    def _row_to_question(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "subject": row["subject"],
            "chapter": row["chapter"],
            "topic": row["topic"],
            "question": row["question"],
            "options": [row["option_a"], row["option_b"], row["option_c"], row["option_d"]],
            "correct_option": row["correct_option"],
            "explanation": row["explanation"],
        }

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection
