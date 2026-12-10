"""Layer 3: Data Access Repositories for SQLite persistence."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Optional

from fpms.data.database import DEFAULT_DB_PATH, get_connection
from fpms.models.entities import (
    Milestone,
    PaymentReceipt,
    Project,
    Proposal,
    User,
    utc_now_iso,
)
from fpms.patterns.factory import UserFactory


class BaseRepository:
    """Base repository providing scoped SQLite connections."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = db_path

    def _connect(self):
        return get_connection(self.db_path)


class UserRepository(BaseRepository):
    """Data access for User entities."""

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> User:
        pwd_hash = row["password_hash"] if "password_hash" in row.keys() else ""
        return UserFactory.create_user(
            user_id=row["user_id"],
            name=row["name"],
            email=row["email"],
            role=row["role"],
            skills=row["skills"] or "",
            password_hash=pwd_hash or "",
        )

    def create(self, user: User) -> User:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO users (name, email, role, skills, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user.name,
                    user.email,
                    user.role,
                    user.skills,
                    user.password_hash,
                    user.created_at,
                ),
            )
            user.user_id = cursor.lastrowid
        return user

    def get_by_id(self, user_id: int) -> Optional[User]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
            return self._row_to_user(row) if row else None

    def get_by_email(self, email: str) -> Optional[User]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
            ).fetchone()
            return self._row_to_user(row) if row else None

    def list_all(self) -> list[User]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM users ORDER BY user_id ASC").fetchall()
            return [self._row_to_user(r) for r in rows]


class ProjectRepository(BaseRepository):
    """Data access for Project entities."""

    @staticmethod
    def _row_to_project(row: sqlite3.Row) -> Project:
        return Project(
            project_id=row["project_id"],
            title=row["title"],
            description=row["description"],
            budget_usd=float(row["budget_usd"]),
            client_id=row["client_id"],
            freelancer_id=row["freelancer_id"],
            status=row["status"],
            created_at=row["created_at"],
        )

    def create(self, project: Project) -> Project:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO projects (
                    title, description, budget_usd, client_id, freelancer_id, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    project.title,
                    project.description,
                    project.budget_usd,
                    project.client_id,
                    project.freelancer_id,
                    project.status,
                    project.created_at,
                ),
            )
            project.project_id = cursor.lastrowid
        return project

    def get_by_id(self, project_id: int) -> Optional[Project]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM projects WHERE project_id = ?", (project_id,)
            ).fetchone()
            return self._row_to_project(row) if row else None

    def list_all(self, status: Optional[str] = None) -> list[Project]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM projects WHERE status = ? ORDER BY project_id DESC",
                    (status,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM projects ORDER BY project_id DESC"
                ).fetchall()
            return [self._row_to_project(r) for r in rows]

    def update(self, project: Project) -> Project:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE projects
                SET title = ?, description = ?, budget_usd = ?, freelancer_id = ?, status = ?
                WHERE project_id = ?
                """,
                (
                    project.title,
                    project.description,
                    project.budget_usd,
                    project.freelancer_id,
                    project.status,
                    project.project_id,
                ),
            )
        return project


class ProposalRepository(BaseRepository):
    """Data access for Proposal entities."""

    @staticmethod
    def _row_to_proposal(row: sqlite3.Row) -> Proposal:
        return Proposal(
            proposal_id=row["proposal_id"],
            project_id=row["project_id"],
            freelancer_id=row["freelancer_id"],
            bid_amount_usd=float(row["bid_amount_usd"]),
            cover_letter=row["cover_letter"],
            status=row["status"],
            created_at=row["created_at"],
        )

    def create(self, proposal: Proposal) -> Proposal:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO proposals (
                    project_id, freelancer_id, bid_amount_usd, cover_letter, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal.project_id,
                    proposal.freelancer_id,
                    proposal.bid_amount_usd,
                    proposal.cover_letter,
                    proposal.status,
                    proposal.created_at,
                ),
            )
            proposal.proposal_id = cursor.lastrowid
        return proposal

    def get_by_id(self, proposal_id: int) -> Optional[Proposal]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM proposals WHERE proposal_id = ?", (proposal_id,)
            ).fetchone()
            return self._row_to_proposal(row) if row else None

    def list_by_project(self, project_id: int) -> list[Proposal]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM proposals WHERE project_id = ? ORDER BY proposal_id DESC",
                (project_id,),
            ).fetchall()
            return [self._row_to_proposal(r) for r in rows]

    def update_status(self, proposal_id: int, status: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE proposals SET status = ? WHERE proposal_id = ?",
                (status, proposal_id),
            )

    def reject_other_proposals(self, project_id: int, accepted_proposal_id: int) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE proposals
                SET status = 'Rejected'
                WHERE project_id = ? AND proposal_id != ?
                """,
                (project_id, accepted_proposal_id),
            )


class MilestoneRepository(BaseRepository):
    """Data access for Milestone and PaymentReceipt entities."""

    @staticmethod
    def _row_to_milestone(row: sqlite3.Row) -> Milestone:
        return Milestone(
            milestone_id=row["milestone_id"],
            project_id=row["project_id"],
            title=row["title"],
            description=row["description"],
            amount_usd=float(row["amount_usd"]),
            due_date=row["due_date"],
            status=row["status"],
            deliverable_note=row["deliverable_note"] or "",
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_payment(row: sqlite3.Row) -> PaymentReceipt:
        return PaymentReceipt(
            payment_id=row["payment_id"],
            milestone_id=row["milestone_id"],
            project_id=row["project_id"],
            payer_id=row["payer_id"],
            payee_id=row["payee_id"],
            gateway=row["gateway"],
            amount_usd=float(row["amount_usd"]),
            converted_amount=row["converted_amount"],
            transaction_ref=row["transaction_ref"],
            status=row["status"],
            created_at=row["created_at"],
        )

    def create(self, milestone: Milestone) -> Milestone:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO milestones (
                    project_id, title, description, amount_usd, due_date, status, deliverable_note, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    milestone.project_id,
                    milestone.title,
                    milestone.description,
                    milestone.amount_usd,
                    milestone.due_date,
                    milestone.status,
                    milestone.deliverable_note,
                    milestone.created_at,
                ),
            )
            milestone.milestone_id = cursor.lastrowid
        return milestone

    def get_by_id(self, milestone_id: int) -> Optional[Milestone]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM milestones WHERE milestone_id = ?", (milestone_id,)
            ).fetchone()
            return self._row_to_milestone(row) if row else None

    def list_by_project(self, project_id: int) -> list[Milestone]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM milestones WHERE project_id = ? ORDER BY milestone_id ASC",
                (project_id,),
            ).fetchall()
            return [self._row_to_milestone(r) for r in rows]

    def update(self, milestone: Milestone) -> Milestone:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE milestones
                SET status = ?, deliverable_note = ?
                WHERE milestone_id = ?
                """,
                (milestone.status, milestone.deliverable_note, milestone.milestone_id),
            )
        return milestone

    def save_payment(self, receipt: PaymentReceipt) -> PaymentReceipt:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO payments (
                    milestone_id, project_id, payer_id, payee_id, gateway,
                    amount_usd, converted_amount, transaction_ref, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    receipt.milestone_id,
                    receipt.project_id,
                    receipt.payer_id,
                    receipt.payee_id,
                    receipt.gateway,
                    receipt.amount_usd,
                    receipt.converted_amount,
                    receipt.transaction_ref,
                    receipt.status,
                    receipt.created_at,
                ),
            )
            receipt.payment_id = cursor.lastrowid
        return receipt

    def list_payments(self) -> list[PaymentReceipt]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM payments ORDER BY payment_id DESC"
            ).fetchall()
            return [self._row_to_payment(r) for r in rows]


class NotificationRepository(BaseRepository):
    """Data access for Notification records."""

    def create(self, user_id: int, event_type: str, message: str) -> dict[str, Any]:
        created_at = utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO notifications (user_id, event_type, message, is_read, created_at)
                VALUES (?, ?, ?, 0, ?)
                """,
                (user_id, event_type, message, created_at),
            )
            return {
                "notification_id": cursor.lastrowid,
                "user_id": user_id,
                "event_type": event_type,
                "message": message,
                "is_read": False,
                "created_at": created_at,
            }

    def list_by_user(self, user_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY notification_id DESC",
                (user_id,),
            ).fetchall()
            return [
                {
                    "notification_id": r["notification_id"],
                    "user_id": r["user_id"],
                    "event_type": r["event_type"],
                    "message": r["message"],
                    "is_read": bool(r["is_read"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
