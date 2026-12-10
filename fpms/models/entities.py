"""Domain models and abstract User hierarchy for FPMS."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class User(ABC):
    """Abstract base User entity with role-based permissions."""

    user_id: Optional[int]
    name: str
    email: str
    role: str
    skills: str = ""
    password_hash: str = ""
    created_at: str = field(default_factory=utc_now_iso)

    @abstractmethod
    def get_permissions(self) -> list[str]:
        """Return the list of RBAC permissions granted to this user role."""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("password_hash", None)
        data["permissions"] = self.get_permissions()
        return data


@dataclass
class Client(User):
    """Client user who posts projects, reviews proposals, and pays milestones."""

    def __post_init__(self) -> None:
        self.role = "Client"

    def get_permissions(self) -> list[str]:
        return [
            "post_project",
            "view_projects",
            "accept_proposal",
            "create_milestone",
            "request_revision",
            "approve_pay_milestone",
            "view_notifications",
        ]


@dataclass
class Freelancer(User):
    """Freelancer user who browses open projects, submits proposals, and delivers milestones."""

    def __post_init__(self) -> None:
        self.role = "Freelancer"

    def get_permissions(self) -> list[str]:
        return [
            "view_projects",
            "submit_proposal",
            "submit_milestone",
            "view_notifications",
        ]


@dataclass
class Admin(User):
    """Administrator user with platform-wide oversight and audit access."""

    def __post_init__(self) -> None:
        self.role = "Admin"

    def get_permissions(self) -> list[str]:
        return [
            "view_projects",
            "view_users",
            "register_user",
            "view_payment_audit",
            "view_notifications",
        ]


@dataclass
class Project:
    """Freelance project posted by a client."""

    project_id: Optional[int]
    title: str
    description: str
    budget_usd: float
    client_id: int
    freelancer_id: Optional[int] = None
    status: str = "Open"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Proposal:
    """Proposal submitted by a freelancer for an open project."""

    proposal_id: Optional[int]
    project_id: int
    freelancer_id: int
    bid_amount_usd: float
    cover_letter: str
    status: str = "Pending"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Milestone:
    """Deliverable milestone within an assigned project."""

    milestone_id: Optional[int]
    project_id: int
    title: str
    description: str
    amount_usd: float
    due_date: str
    status: str = "Pending"
    deliverable_note: str = ""
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PaymentReceipt:
    """Standardized payment receipt returned by PaymentProcessor adapters and stored in DB."""

    payment_id: Optional[int]
    milestone_id: int
    project_id: int
    payer_id: int
    payee_id: int
    gateway: str
    amount_usd: float
    converted_amount: str
    transaction_ref: str
    status: str = "Completed"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
