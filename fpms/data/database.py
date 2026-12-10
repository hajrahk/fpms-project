"""Layer 4: SQLite database schema initialization and idempotent seed data."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from fpms.patterns.factory import hash_password

DEFAULT_DB_PATH = Path(os.getenv("FPMS_DB_PATH", "fpms.db"))


@contextmanager
def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with PRAGMA foreign_keys = ON, committing and closing on exit."""
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create all FPMS tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                role TEXT NOT NULL CHECK(role IN ('Client', 'Freelancer', 'Admin')),
                skills TEXT DEFAULT '',
                password_hash TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                project_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                budget_usd REAL NOT NULL CHECK(budget_usd > 0),
                client_id INTEGER NOT NULL,
                freelancer_id INTEGER,
                status TEXT NOT NULL CHECK(status IN ('Open', 'In Progress', 'Completed')),
                created_at TEXT NOT NULL,
                FOREIGN KEY (client_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (freelancer_id) REFERENCES users(user_id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS proposals (
                proposal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                freelancer_id INTEGER NOT NULL,
                bid_amount_usd REAL NOT NULL CHECK(bid_amount_usd > 0),
                cover_letter TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('Pending', 'Accepted', 'Rejected')),
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
                FOREIGN KEY (freelancer_id) REFERENCES users(user_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS milestones (
                milestone_id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                amount_usd REAL NOT NULL CHECK(amount_usd > 0),
                due_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('Pending', 'Submitted', 'Revision Requested', 'Approved & Paid')),
                deliverable_note TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS payments (
                payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                milestone_id INTEGER NOT NULL,
                project_id INTEGER NOT NULL,
                payer_id INTEGER NOT NULL,
                payee_id INTEGER NOT NULL,
                gateway TEXT NOT NULL CHECK(gateway IN ('Stripe', 'JazzCash')),
                amount_usd REAL NOT NULL CHECK(amount_usd > 0),
                converted_amount TEXT NOT NULL,
                transaction_ref TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (milestone_id) REFERENCES milestones(milestone_id) ON DELETE CASCADE,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
                FOREIGN KEY (payer_id) REFERENCES users(user_id),
                FOREIGN KEY (payee_id) REFERENCES users(user_id)
            );

            CREATE TABLE IF NOT EXISTS notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
            );
            """
        )
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "password_hash" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''")
        empty_rows = conn.execute(
            "SELECT user_id FROM users WHERE password_hash = '' OR password_hash IS NULL"
        ).fetchall()
        if empty_rows:
            default_hash = hash_password("demo123")
            conn.executemany(
                "UPDATE users SET password_hash = ? WHERE user_id = ?",
                [(default_hash, r["user_id"]) for r in empty_rows],
            )


def seed_data(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Seed demo users (Sarah Ahmed, Ali Hassan, Zainab Malik, System Admin) and 1 open project."""
    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            return

        now = "2026-12-01T10:00:00+00:00"
        default_hash = hash_password("demo123")
        users = [
            ("Sarah Ahmed", "sarah.ahmed@client.io", "Client", "Product Management, SaaS", default_hash, now),
            ("Ali Hassan", "ali.hassan@freelance.dev", "Freelancer", "Python, FastAPI, Streamlit, SQLite", default_hash, now),
            ("Zainab Malik", "zainab.malik@studio.design", "Freelancer", "UI/UX Design, React, Analytics", default_hash, now),
            ("System Admin", "admin@fpms.io", "Admin", "Platform Governance, Auditing", default_hash, now),
        ]
        conn.executemany(
            """
            INSERT INTO users (name, email, role, skills, password_hash, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            users,
        )

        # 1 open project posted by Sarah Ahmed (user_id=1)
        conn.execute(
            """
            INSERT INTO projects (title, description, budget_usd, client_id, freelancer_id, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "SaaS Customer Portal & Billing Dashboard",
                "Build a responsive customer portal with milestone tracking and Stripe/JazzCash payouts.",
                1800.0,
                1,
                None,
                "Open",
                now,
            ),
        )
