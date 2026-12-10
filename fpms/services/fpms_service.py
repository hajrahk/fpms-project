"""Layer 2: FPMSService coordinating repositories, RBAC, and GoF design patterns."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fpms.data.database import DEFAULT_DB_PATH, init_db, seed_data
from fpms.data.repositories import (
    MilestoneRepository,
    NotificationRepository,
    ProjectRepository,
    ProposalRepository,
    UserRepository,
)
from fpms.models.entities import (
    Milestone,
    PaymentReceipt,
    Project,
    Proposal,
    User,
)
from fpms.patterns.adapter import get_payment_adapter
from fpms.patterns.factory import UserFactory, hash_password, verify_password
from fpms.patterns.observer import DatabaseNotificationObserver, ProjectEventManager


class FPMSError(Exception):
    """Base domain exception."""


class AuthorizationError(FPMSError):
    """Raised when a user lacks required RBAC permission or resource ownership."""


class NotFoundError(FPMSError):
    """Raised when a requested resource does not exist."""


class ValidationError(FPMSError):
    """Raised when business rules or input validation fail."""


class FPMSService:
    """Layer 2 orchestrator enforcing RBAC and coordinating Layer 3/4 + Patterns."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH, seed: bool = True) -> None:
        self.db_path = db_path
        init_db(self.db_path)
        if seed:
            seed_data(self.db_path)

        self.users = UserRepository(self.db_path)
        self.projects = ProjectRepository(self.db_path)
        self.proposals = ProposalRepository(self.db_path)
        self.milestones = MilestoneRepository(self.db_path)
        self.notifications = NotificationRepository(self.db_path)

        self.event_manager = ProjectEventManager()
        self.db_observer = DatabaseNotificationObserver(self.notifications.create)
        self.event_manager.subscribe("*", self.db_observer)

    @staticmethod
    def _require_permission(user: User, permission: str) -> None:
        if permission not in user.get_permissions():
            raise AuthorizationError(
                f"User '{user.name}' (role: {user.role}) lacks '{permission}' permission."
            )

    def get_user(self, user_id: int) -> User:
        user = self.users.get_by_id(user_id)
        if not user:
            raise NotFoundError(f"User {user_id} not found.")
        return user

    def list_users(self) -> list[User]:
        return self.users.list_all()

    def register_user(
        self,
        name: str,
        email: str,
        role: str,
        skills: str = "",
        password: str = "demo123",
    ) -> User:
        if not name.strip() or not email.strip():
            raise ValidationError("Name and email are required.")
        if len(password) < 4:
            raise ValidationError("Password must be at least 4 characters.")
        if self.users.get_by_email(email):
            raise ValidationError(f"Email '{email}' is already registered.")
        try:
            user = UserFactory.create_user(
                user_id=None,
                name=name,
                email=email,
                role=role,
                skills=skills,
                password_hash=hash_password(password),
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        created = self.users.create(user)
        self.event_manager.notify(
            "USER_REGISTERED",
            {
                "recipient_ids": [created.user_id],
                "message": f"Welcome to FPMS, {created.name} ({created.role})!",
            },
        )
        return created

    def authenticate_user(self, email: str, password: str) -> User:
        if not email.strip() or not password:
            raise ValidationError("Email and password are required.")
        user = self.users.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise AuthorizationError("Invalid email or password.")
        return user

    def post_project(
        self, client_id: int, title: str, description: str, budget_usd: float
    ) -> Project:
        client = self.get_user(client_id)
        self._require_permission(client, "post_project")
        if not title.strip() or not description.strip():
            raise ValidationError("Project title and description are required.")
        if budget_usd <= 0:
            raise ValidationError("Budget must be greater than zero.")

        project = self.projects.create(
            Project(
                project_id=None,
                title=title.strip(),
                description=description.strip(),
                budget_usd=float(budget_usd),
                client_id=client.user_id,  # type: ignore[arg-type]
                status="Open",
            )
        )
        self.event_manager.notify(
            "PROJECT_POSTED",
            {
                "recipient_ids": [client.user_id],
                "message": f"Project '{project.title}' posted with budget ${project.budget_usd:,.2f}.",
            },
        )
        return project

    def list_projects(self, status: Optional[str] = None) -> list[Project]:
        return self.projects.list_all(status=status)

    def get_project(self, project_id: int) -> Project:
        project = self.projects.get_by_id(project_id)
        if not project:
            raise NotFoundError(f"Project {project_id} not found.")
        return project

    def submit_proposal(
        self, freelancer_id: int, project_id: int, bid_amount_usd: float, cover_letter: str
    ) -> Proposal:
        freelancer = self.get_user(freelancer_id)
        self._require_permission(freelancer, "submit_proposal")
        project = self.get_project(project_id)
        if project.status != "Open":
            raise ValidationError("Proposals can only be submitted on Open projects.")
        if bid_amount_usd <= 0:
            raise ValidationError("Bid amount must be greater than zero.")
        if not cover_letter.strip():
            raise ValidationError("Cover letter is required.")

        proposal = self.proposals.create(
            Proposal(
                proposal_id=None,
                project_id=project_id,
                freelancer_id=freelancer_id,
                bid_amount_usd=float(bid_amount_usd),
                cover_letter=cover_letter.strip(),
                status="Pending",
            )
        )
        self.event_manager.notify(
            "PROPOSAL_SUBMITTED",
            {
                "recipient_ids": [project.client_id],
                "message": (
                    f"{freelancer.name} submitted a ${proposal.bid_amount_usd:,.2f} proposal "
                    f"for '{project.title}'."
                ),
            },
        )
        return proposal

    def list_project_proposals(self, project_id: int) -> list[Proposal]:
        self.get_project(project_id)
        return self.proposals.list_by_project(project_id)

    def accept_proposal(self, client_id: int, proposal_id: int) -> Project:
        client = self.get_user(client_id)
        self._require_permission(client, "accept_proposal")
        proposal = self.proposals.get_by_id(proposal_id)
        if not proposal:
            raise NotFoundError(f"Proposal {proposal_id} not found.")
        project = self.get_project(proposal.project_id)
        if project.client_id != client_id:
            raise AuthorizationError("Only the project owner can accept proposals.")
        if project.status != "Open":
            raise ValidationError("Project is no longer Open.")

        self.proposals.update_status(proposal_id, "Accepted")
        self.proposals.reject_other_proposals(project.project_id, proposal_id)  # type: ignore[arg-type]
        project.freelancer_id = proposal.freelancer_id
        project.status = "In Progress"
        self.projects.update(project)

        self.event_manager.notify(
            "PROPOSAL_ACCEPTED",
            {
                "recipient_ids": [proposal.freelancer_id, project.client_id],
                "message": f"Proposal #{proposal_id} accepted for '{project.title}'. Project is now In Progress!",
            },
        )
        return project

    def create_milestone(
        self,
        client_id: int,
        project_id: int,
        title: str,
        description: str,
        amount_usd: float,
        due_date: str,
    ) -> Milestone:
        client = self.get_user(client_id)
        self._require_permission(client, "create_milestone")
        project = self.get_project(project_id)
        if project.client_id != client_id:
            raise AuthorizationError("Only the project owner can create milestones.")
        if amount_usd <= 0:
            raise ValidationError("Milestone amount must be greater than zero.")
        if not title.strip():
            raise ValidationError("Milestone title is required.")

        milestone = self.milestones.create(
            Milestone(
                milestone_id=None,
                project_id=project_id,
                title=title.strip(),
                description=description.strip(),
                amount_usd=float(amount_usd),
                due_date=due_date.strip(),
                status="Pending",
            )
        )
        recipients = [project.client_id]
        if project.freelancer_id:
            recipients.append(project.freelancer_id)
        self.event_manager.notify(
            "MILESTONE_CREATED",
            {
                "recipient_ids": recipients,
                "message": f"Milestone '{milestone.title}' (${milestone.amount_usd:,.2f}) created for '{project.title}'.",
            },
        )
        return milestone

    def list_project_milestones(self, project_id: int) -> list[Milestone]:
        self.get_project(project_id)
        return self.milestones.list_by_project(project_id)

    def submit_milestone_deliverable(
        self, freelancer_id: int, milestone_id: int, deliverable_note: str
    ) -> Milestone:
        freelancer = self.get_user(freelancer_id)
        self._require_permission(freelancer, "submit_milestone")
        milestone = self.milestones.get_by_id(milestone_id)
        if not milestone:
            raise NotFoundError(f"Milestone {milestone_id} not found.")
        project = self.get_project(milestone.project_id)
        if project.freelancer_id != freelancer_id:
            raise AuthorizationError("Only the assigned freelancer can submit deliverables.")
        if milestone.status == "Approved & Paid":
            raise ValidationError("Cannot submit deliverable for an already paid milestone.")

        milestone.status = "Submitted"
        milestone.deliverable_note = deliverable_note.strip()
        self.milestones.update(milestone)

        self.event_manager.notify(
            "MILESTONE_SUBMITTED",
            {
                "recipient_ids": [project.client_id],
                "message": f"{freelancer.name} submitted deliverable for '{milestone.title}'.",
            },
        )
        return milestone

    def request_milestone_revision(
        self, client_id: int, milestone_id: int, feedback: str
    ) -> Milestone:
        client = self.get_user(client_id)
        self._require_permission(client, "request_revision")
        milestone = self.milestones.get_by_id(milestone_id)
        if not milestone:
            raise NotFoundError(f"Milestone {milestone_id} not found.")
        project = self.get_project(milestone.project_id)
        if project.client_id != client_id:
            raise AuthorizationError("Only the project owner can request revisions.")
        if milestone.status == "Approved & Paid":
            raise ValidationError("Cannot request revision on an already paid milestone.")

        milestone.status = "Revision Requested"
        if feedback.strip():
            milestone.deliverable_note = f"Revision feedback: {feedback.strip()}"
        self.milestones.update(milestone)

        if project.freelancer_id:
            self.event_manager.notify(
                "REVISION_REQUESTED",
                {
                    "recipient_ids": [project.freelancer_id],
                    "message": f"Revision requested on '{milestone.title}': {feedback.strip()}",
                },
            )
        return milestone

    def approve_and_pay_milestone(
        self, client_id: int, milestone_id: int, gateway_name: str
    ) -> tuple[Milestone, PaymentReceipt]:
        client = self.get_user(client_id)
        self._require_permission(client, "approve_pay_milestone")
        milestone = self.milestones.get_by_id(milestone_id)
        if not milestone:
            raise NotFoundError(f"Milestone {milestone_id} not found.")
        project = self.get_project(milestone.project_id)
        if project.client_id != client_id:
            raise AuthorizationError("Only the project owner can approve and pay milestones.")
        if not project.freelancer_id:
            raise ValidationError("Cannot pay milestone: no freelancer assigned to project.")
        if milestone.status == "Approved & Paid":
            raise ValidationError("Milestone is already Approved & Paid.")

        try:
            adapter = get_payment_adapter(gateway_name)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        receipt = adapter.process_payment(
            amount_usd=milestone.amount_usd,
            milestone_id=milestone.milestone_id,  # type: ignore[arg-type]
            project_id=project.project_id,  # type: ignore[arg-type]
            payer_id=project.client_id,
            payee_id=project.freelancer_id,
        )
        saved_receipt = self.milestones.save_payment(receipt)

        milestone.status = "Approved & Paid"
        self.milestones.update(milestone)

        # Auto-complete project when all milestones are approved & paid
        all_milestones = self.milestones.list_by_project(project.project_id)  # type: ignore[arg-type]
        if all_milestones and all(m.status == "Approved & Paid" for m in all_milestones):
            project.status = "Completed"
            self.projects.update(project)

        self.event_manager.notify(
            "MILESTONE_PAID",
            {
                "recipient_ids": [project.freelancer_id, project.client_id],
                "message": (
                    f"Milestone '{milestone.title}' approved & paid (${saved_receipt.amount_usd:,.2f} "
                    f"via {saved_receipt.gateway} / {saved_receipt.converted_amount}, Ref: {saved_receipt.transaction_ref})."
                ),
            },
        )
        return milestone, saved_receipt

    def get_notifications(self, user_id: int) -> list[dict[str, Any]]:
        user = self.get_user(user_id)
        self._require_permission(user, "view_notifications")
        return self.notifications.list_by_user(user_id)

    def get_payment_audit_logs(self, admin_id: Optional[int] = None) -> list[PaymentReceipt]:
        if admin_id is not None:
            admin = self.get_user(admin_id)
            self._require_permission(admin, "view_payment_audit")
        return self.milestones.list_payments()
