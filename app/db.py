from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


class Database:
    def __init__(self, path: str) -> None:
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    telegram_id INTEGER PRIMARY KEY,
                    username TEXT,
                    full_name TEXT NOT NULL,
                    school_class TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    goal TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS trial_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    preferred_time TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'new',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
                );

                CREATE TABLE IF NOT EXISTS materials (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS homework (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS submissions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    homework_id INTEGER NOT NULL,
                    telegram_id INTEGER NOT NULL,
                    answer_type TEXT NOT NULL,
                    answer_value TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'submitted',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (homework_id) REFERENCES homework(id),
                    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
                );

                CREATE TABLE IF NOT EXISTS questions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'new',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (telegram_id) REFERENCES users(telegram_id)
                );
                """
            )

    def upsert_user(
        self,
        telegram_id: int,
        username: str | None,
        full_name: str,
        school_class: str,
        subject: str,
        goal: str,
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO users (
                    telegram_id, username, full_name, school_class, subject, goal
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(telegram_id) DO UPDATE SET
                    username = excluded.username,
                    full_name = excluded.full_name,
                    school_class = excluded.school_class,
                    subject = excluded.subject,
                    goal = excluded.goal
                """,
                (telegram_id, username, full_name, school_class, subject, goal),
            )

    def get_user(self, telegram_id: int) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            ).fetchone()

    def create_trial_request(self, telegram_id: int, preferred_time: str) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO trial_requests (telegram_id, preferred_time)
                VALUES (?, ?)
                """,
                (telegram_id, preferred_time),
            )
            return int(cursor.lastrowid)

    def list_trial_requests(self, limit: int = 20) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(
                connection.execute(
                    """
                    SELECT tr.*, u.full_name, u.school_class, u.subject, u.username
                    FROM trial_requests tr
                    JOIN users u ON u.telegram_id = tr.telegram_id
                    ORDER BY tr.id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            )

    def add_material(self, subject: str, title: str, content: str) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO materials (subject, title, content) VALUES (?, ?, ?)",
                (subject, title, content),
            )
            return int(cursor.lastrowid)

    def list_materials(self, subject: str) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(
                connection.execute(
                    """
                    SELECT * FROM materials
                    WHERE subject = ? OR subject = 'Все предметы'
                    ORDER BY id DESC
                    """,
                    (subject,),
                ).fetchall()
            )

    def add_homework(self, subject: str, title: str, description: str) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO homework (subject, title, description)
                VALUES (?, ?, ?)
                """,
                (subject, title, description),
            )
            return int(cursor.lastrowid)

    def list_homework(self, subject: str) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(
                connection.execute(
                    """
                    SELECT * FROM homework
                    WHERE active = 1 AND (subject = ? OR subject = 'Все предметы')
                    ORDER BY id DESC
                    """,
                    (subject,),
                ).fetchall()
            )

    def get_homework(self, homework_id: int) -> sqlite3.Row | None:
        with self.connect() as connection:
            return connection.execute(
                "SELECT * FROM homework WHERE id = ?", (homework_id,)
            ).fetchone()

    def create_submission(
        self,
        homework_id: int,
        telegram_id: int,
        answer_type: str,
        answer_value: str,
    ) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO submissions (
                    homework_id, telegram_id, answer_type, answer_value
                ) VALUES (?, ?, ?, ?)
                """,
                (homework_id, telegram_id, answer_type, answer_value),
            )
            return int(cursor.lastrowid)

    def create_question(self, telegram_id: int, question: str) -> int:
        with self.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO questions (telegram_id, question) VALUES (?, ?)",
                (telegram_id, question),
            )
            return int(cursor.lastrowid)

    def list_users(self, limit: int = 50) -> list[sqlite3.Row]:
        with self.connect() as connection:
            return list(
                connection.execute(
                    "SELECT * FROM users ORDER BY created_at DESC LIMIT ?", (limit,)
                ).fetchall()
            )

    def counts(self) -> dict[str, int]:
        with self.connect() as connection:
            result: dict[str, int] = {}
            for table in ("users", "trial_requests", "homework", "submissions", "questions"):
                row = connection.execute(f"SELECT COUNT(*) AS count FROM {table}").fetchone()
                result[table] = int(row["count"])
            return result

