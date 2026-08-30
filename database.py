"""SQLite storage and seed data for the NEET UG practice bot."""

from __future__ import annotations

import random
import sqlite3
from pathlib import Path
from typing import Any


DATABASE_PATH = Path(__file__).with_name("neet_practice.db")
RANDOM_ID_BATCH_SIZE = 128

SAMPLE_QUESTIONS = [
    {
        "subject": "Physics",
        "chapter": "Kinematics",
        "topic": "Uniformly Accelerated Motion",
        "question": "A body moving with uniform acceleration has its velocity changed from 10 m/s to 30 m/s in 5 s. What is its acceleration?",
        "options": ["2 m/s²", "4 m/s²", "5 m/s²", "8 m/s²"],
        "correct_option": 1,
        "explanation": "Using a = (v − u) / t = (30 − 10) / 5 = 4 m/s².",
        "difficulty": "Medium",
        "source": "MCQ",
        "year": None,
    },
    {
        "subject": "Physics",
        "chapter": "Electrostatics",
        "topic": "Electric Charge and Its Unit",
        "question": "What is the SI unit of electric charge?",
        "options": ["Volt", "Ohm", "Coulomb", "Ampere"],
        "correct_option": 2,
        "explanation": "Electric charge is measured in coulombs (C).",
        "difficulty": "Easy",
        "source": "MCQ",
        "year": None,
    },
    {
        "subject": "Physics",
        "chapter": "Work, Energy and Power",
        "topic": "Kinetic Energy",
        "question": "The kinetic energy of an object is proportional to which power of its velocity?",
        "options": ["First power", "Second power", "Third power", "Square root"],
        "correct_option": 1,
        "explanation": "Kinetic energy is KE = ½mv², so it is proportional to v².",
        "difficulty": "Medium",
        "source": "PYQ",
        "year": 2022,
    },
    {
        "subject": "Chemistry",
        "chapter": "Equilibrium",
        "topic": "pH of Solutions",
        "question": "What is the pH of a neutral solution at 25°C?",
        "options": ["0", "5", "7", "14"],
        "correct_option": 2,
        "explanation": "At 25°C, a neutral solution has equal H⁺ and OH⁻ concentrations and a pH of 7.",
        "difficulty": "Easy",
        "source": "NCERT",
        "year": None,
    },
    {
        "subject": "Chemistry",
        "chapter": "Some Basic Principles of Organic Chemistry",
        "topic": "Acid-Carbonate Reaction",
        "question": "Which gas is released when an acid reacts with a metal carbonate?",
        "options": ["Oxygen", "Hydrogen", "Carbon dioxide", "Nitrogen"],
        "correct_option": 2,
        "explanation": "Acid + metal carbonate produces salt, water, and carbon dioxide.",
        "difficulty": "Easy",
        "source": "NCERT",
        "year": None,
    },
    {
        "subject": "Chemistry",
        "chapter": "Some Basic Concepts of Chemistry",
        "topic": "Atomic Structure",
        "question": "The atomic number of an element represents the number of:",
        "options": ["Neutrons", "Protons", "Nucleons", "Isotopes"],
        "correct_option": 1,
        "explanation": "The atomic number is the number of protons in the nucleus.",
        "difficulty": "Easy",
        "source": "MCQ",
        "year": None,
    },
    {
        "subject": "Biology",
        "chapter": "Cell: The Unit of Life",
        "topic": "Cell Organelles",
        "question": "Which organelle is known as the powerhouse of the cell?",
        "options": ["Nucleus", "Ribosome", "Mitochondrion", "Golgi apparatus"],
        "correct_option": 2,
        "explanation": "Mitochondria produce most of the cell's ATP through cellular respiration.",
        "difficulty": "Easy",
        "source": "NCERT",
        "year": None,
    },
    {
        "subject": "Biology",
        "chapter": "Principles of Inheritance and Variation",
        "topic": "Genes and Heredity",
        "question": "What is the basic unit of heredity?",
        "options": ["Cell", "Gene", "Tissue", "Chromosome"],
        "correct_option": 1,
        "explanation": "A gene is the basic unit of heredity and carries information for a trait.",
        "difficulty": "Easy",
        "source": "MCQ",
        "year": None,
    },
    {
        "subject": "Biology",
        "chapter": "Plant Physiology",
        "topic": "Photosynthetic Pigments",
        "question": "Which pigment gives plants their green colour?",
        "options": ["Carotene", "Xanthophyll", "Chlorophyll", "Anthocyanin"],
        "correct_option": 2,
        "explanation": "Chlorophyll absorbs light for photosynthesis and reflects green light.",
        "difficulty": "Easy",
        "source": "PYQ",
        "year": 2021,
    },
    {
        "subject": "Biology",
        "chapter": "Human Physiology",
        "topic": "Respiratory System",
        "question": "In which part of the human respiratory system does gas exchange occur?",
        "options": ["Trachea", "Bronchi", "Alveoli", "Diaphragm"],
        "correct_option": 2,
        "explanation": "Tiny air sacs called alveoli provide the surface for oxygen and carbon dioxide exchange.",
        "difficulty": "Medium",
        "source": "PYQ",
        "year": 2023,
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
                CREATE INDEX IF NOT EXISTS idx_questions_subject_active_chapter_topic_id
                ON questions (subject, is_active, chapter, topic, id)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_questions_source_difficulty_year
                ON questions (source, difficulty, year, is_active)
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_questions_year
                ON questions (year, is_active)
                """
            )
            # The old index had is_active after the hierarchy columns, which
            # made the frequent active-question lookups less selective.
            connection.execute("DROP INDEX IF EXISTS idx_questions_custom_filters")
            self._backfill_sample_metadata(connection)
            question_count = connection.execute(
                "SELECT COUNT(*) FROM questions WHERE is_active = 1"
            ).fetchone()[0]
            if question_count == 0:
                connection.executemany(
                    """
                    INSERT INTO questions (
                        subject, chapter, topic, question, option_a, option_b,
                        option_c, option_d, correct_option, explanation, difficulty, source, year
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                            item.get("difficulty"),
                            item.get("source"),
                            item.get("year"),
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

        Start at a random indexed position and inspect small ID batches. This
        avoids sorting or loading an entire subject into memory while retaining
        the existing no-repeat behavior.
        """
        excluded = excluded_ids or set()
        with self._connect() as connection:
            total_questions = connection.execute(
                """
                SELECT COUNT(*)
                FROM questions
                WHERE subject = ? AND is_active = 1
                """,
                (subject,),
            ).fetchone()[0]
            if total_questions == 0:
                return None

            start_offset = random.randrange(total_questions)
            candidate_id = None
            for offset, batch_size in self._random_offset_batches(
                total_questions,
                start_offset,
            ):
                candidate_ids = connection.execute(
                    """
                    SELECT id
                    FROM questions
                    WHERE subject = ? AND is_active = 1
                    ORDER BY id
                    LIMIT ? OFFSET ?
                    """,
                    (subject, batch_size, offset),
                ).fetchall()
                available_ids = [
                    row["id"] for row in candidate_ids if row["id"] not in excluded
                ]
                if available_ids:
                    candidate_id = random.choice(available_ids)
                    break

            if candidate_id is None:
                return None

            row = connection.execute(
                """
                SELECT id, subject, question, option_a, option_b, option_c, option_d,
                       correct_option, explanation, chapter, topic, source, year, difficulty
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

    def get_sources(self) -> list[str]:
        """Get all available question sources."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT source
                FROM questions
                WHERE is_active = 1 AND source IS NOT NULL AND TRIM(source) <> ''
                ORDER BY source
                """
            ).fetchall()
        return [row["source"] for row in rows]

    def get_difficulties(self) -> list[str]:
        """Get all available difficulty levels."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT difficulty
                FROM questions
                WHERE is_active = 1 AND difficulty IS NOT NULL AND TRIM(difficulty) <> ''
                ORDER BY difficulty
                """
            ).fetchall()
        return [row["difficulty"] for row in rows]

    def get_pyq_years(self) -> list[int]:
        """Get all available PYQ years."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT year
                FROM questions
                WHERE is_active = 1 AND source = 'PYQ' AND year IS NOT NULL
                ORDER BY year DESC
                """
            ).fetchall()
        return [row["year"] for row in rows]

    def get_questions_for_test(
        self,
        subjects: list[str],
        chapters: list[str],
        topics: list[str],
        limit: int,
        sources: list[str] | None = None,
        years: list[int] | None = None,
        difficulties: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Return a random test-sized sample from the selected catalog slice.
        
        Filters by subjects, chapters, topics, and optionally by sources, years, and difficulties.
        """
        if not subjects or not chapters or not topics or limit <= 0:
            return []

        subjects = list(dict.fromkeys(subjects))
        chapters = list(dict.fromkeys(chapters))
        topics = list(dict.fromkeys(topics))
        sources = list(dict.fromkeys(sources or []))
        years = list(dict.fromkeys(years or []))
        difficulties = list(dict.fromkeys(difficulties or []))

        subject_placeholders = ", ".join("?" for _ in subjects)
        chapter_placeholders = ", ".join("?" for _ in chapters)
        topic_placeholders = ", ".join("?" for _ in topics)
        
        filter_parameters = [*subjects, *chapters, *topics]
        where_clause = f"""
            WHERE subject IN ({subject_placeholders})
              AND chapter IN ({chapter_placeholders})
              AND topic IN ({topic_placeholders})
              AND is_active = 1
        """
        
        if sources:
            source_placeholders = ", ".join("?" for _ in sources)
            where_clause += f" AND source IN ({source_placeholders})"
            filter_parameters.extend(sources)
        
        if years:
            year_placeholders = ", ".join("?" for _ in years)
            where_clause += f" AND year IN ({year_placeholders})"
            filter_parameters.extend(years)
        
        if difficulties:
            difficulty_placeholders = ", ".join("?" for _ in difficulties)
            where_clause += f" AND difficulty IN ({difficulty_placeholders})"
            filter_parameters.extend(difficulties)

        with self._connect() as connection:
            total_questions = connection.execute(
                f"""
                SELECT COUNT(*)
                FROM questions
                {where_clause}
                """,
                filter_parameters,
            ).fetchone()[0]
            sample_size = min(limit, total_questions)
            if sample_size == 0:
                return []

            # Random offsets use the hierarchy index without building a
            # temporary B-tree for ORDER BY RANDOM(). The requested test size
            # is capped at 50 by the bot, so this remains bounded as the bank
            # grows.
            offsets = random.sample(range(total_questions), sample_size)
            rows = [
                connection.execute(
                    f"""
                    SELECT id, subject, question, option_a, option_b, option_c, option_d,
                           correct_option, explanation, chapter, topic, source, year, difficulty
                    FROM questions
                    {where_clause}
                    ORDER BY id
                    LIMIT 1 OFFSET ?
                    """,
                    [*filter_parameters, offset],
                ).fetchone()
                for offset in offsets
            ]
        return [self._row_to_question(row) for row in rows if row is not None]

    @staticmethod
    def _random_offset_batches(
        total_rows: int,
        start_offset: int,
    ):
        """Yield non-overlapping batches, wrapping at the end of the index."""
        offset = start_offset
        while offset < total_rows:
            batch_size = min(RANDOM_ID_BATCH_SIZE, total_rows - offset)
            yield offset, batch_size
            offset += batch_size

        offset = 0
        while offset < start_offset:
            batch_size = min(RANDOM_ID_BATCH_SIZE, start_offset - offset)
            yield offset, batch_size
            offset += batch_size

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
            "year": "INTEGER",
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
                SET chapter = ?, topic = ?, difficulty = ?, source = ?, year = ?
                WHERE subject = ? AND question = ?
                  AND (chapter IS NULL OR topic IS NULL OR difficulty IS NULL OR source IS NULL)
                """,
                (
                    item["chapter"],
                    item["topic"],
                    item.get("difficulty"),
                    item.get("source"),
                    item.get("year"),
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
            "source": row["source"],
            "year": row["year"],
            "difficulty": row["difficulty"],
        }

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection
