"""Table 5.3 verification tests for FPMS (unittest, temp SQLite DB)."""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from fpms.services.fpms_service import AuthorizationError, FPMSService, ValidationError


class TestTable53(unittest.TestCase):
    """Test cases TC-06 through TC-13 against FPMSService with an isolated temp DB."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_table_5_3.db"
        self.svc = FPMSService(db_path=self.db_path, seed=True)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_tc06_freelancer_accept_proposal_rejected(self) -> None:
        """TC-06: Freelancer attempting accept_proposal raises AuthorizationError."""
        proposal = self.svc.submit_proposal(
            freelancer_id=2,
            project_id=1,
            bid_amount_usd=1500.0,
            cover_letter="Ali proposal",
        )
        with self.assertRaises(AuthorizationError):
            self.svc.accept_proposal(client_id=2, proposal_id=proposal.proposal_id)

    def test_tc07_client_b_acting_on_client_a_project_rejected(self) -> None:
        """TC-07: Client B cannot accept proposals or manage milestones on Client A's project."""
        client_b = self.svc.register_user(
            name="Client B",
            email="clientb@example.com",
            role="Client",
            skills="Operations",
            password="pass1234",
        )
        proposal = self.svc.submit_proposal(
            freelancer_id=2,
            project_id=1,
            bid_amount_usd=1500.0,
            cover_letter="Ready to deliver",
        )
        with self.assertRaises(AuthorizationError):
            self.svc.accept_proposal(client_id=client_b.user_id, proposal_id=proposal.proposal_id)

        # Client A (user_id=1) accepts and creates milestone
        self.svc.accept_proposal(client_id=1, proposal_id=proposal.proposal_id)
        with self.assertRaises(AuthorizationError):
            self.svc.create_milestone(
                client_id=client_b.user_id,
                project_id=1,
                title="Unauthorized Milestone",
                description="Should fail",
                amount_usd=200.0,
                due_date="2026-12-31",
            )

        ms = self.svc.create_milestone(
            client_id=1,
            project_id=1,
            title="Milestone 1",
            description="Valid milestone",
            amount_usd=200.0,
            due_date="2026-12-31",
        )
        with self.assertRaises(AuthorizationError):
            self.svc.request_milestone_revision(
                client_id=client_b.user_id,
                milestone_id=ms.milestone_id,
                feedback="Unauthorized revision",
            )
        with self.assertRaises(AuthorizationError):
            self.svc.approve_and_pay_milestone(
                client_id=client_b.user_id,
                milestone_id=ms.milestone_id,
                gateway_name="Stripe",
            )

    def test_tc08_milestone_revision_loop_and_alert(self) -> None:
        """TC-08: Milestone revision loop Submitted -> Pending -> Submitted + REVISION_REQUESTED alert."""
        proposal = self.svc.submit_proposal(2, 1, 1600.0, "Proposal")
        self.svc.accept_proposal(1, proposal.proposal_id)
        ms = self.svc.create_milestone(1, 1, "Phase 1", "API", 500.0, "2026-12-31")

        submitted = self.svc.submit_milestone_deliverable(2, ms.milestone_id, "v1 link")
        self.assertEqual(submitted.status, "Submitted")

        revised = self.svc.request_milestone_revision(1, ms.milestone_id, "Fix unit tests")
        self.assertEqual(revised.status, "Pending")

        resubmitted = self.svc.submit_milestone_deliverable(2, ms.milestone_id, "v2 link")
        self.assertEqual(resubmitted.status, "Submitted")

        notes = self.svc.get_notifications(2)
        self.assertTrue(
            any(n["event_type"] == "REVISION_REQUESTED" for n in notes),
            "Expected REVISION_REQUESTED notification for freelancer",
        )

    def test_tc09_wrong_password_and_duplicate_email_rejected(self) -> None:
        """TC-09: Wrong password raises AuthorizationError; duplicate email raises ValidationError."""
        with self.assertRaises(AuthorizationError):
            self.svc.authenticate_user("sarah.ahmed@client.io", "wrong_password")

        with self.assertRaises(ValidationError):
            self.svc.register_user(
                name="Duplicate Sarah",
                email="sarah.ahmed@client.io",
                role="Client",
                skills="SaaS",
                password="pass1234",
            )

    def test_tc10_keyword_filtering_of_open_projects(self) -> None:
        """TC-10: Filtering Open projects by keyword matches relevant open listings only."""
        self.svc.post_project(
            client_id=1,
            title="Python FastAPI Backend",
            description="REST API with SQLite and pytest",
            budget_usd=900.0,
        )
        self.svc.post_project(
            client_id=1,
            title="React Native Mobile App",
            description="iOS and Android UI screens",
            budget_usd=1400.0,
        )

        open_projects = self.svc.list_projects(status="Open")
        keyword = "fastapi"
        matches = [
            p
            for p in open_projects
            if keyword in p.title.lower() or keyword in p.description.lower()
        ]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].title, "Python FastAPI Backend")

    def test_tc11_admin_sees_users_projects_and_both_gateways(self) -> None:
        """TC-11: Admin can view all users, projects, and both Stripe and JazzCash payments."""
        p1 = self.svc.submit_proposal(2, 1, 1500.0, "Ali bid")
        self.svc.accept_proposal(1, p1.proposal_id)
        m1 = self.svc.create_milestone(1, 1, "Backend", "API", 500.0, "2026-12-20")
        m2 = self.svc.create_milestone(1, 1, "Frontend", "UI", 1000.0, "2026-12-30")

        self.svc.submit_milestone_deliverable(2, m1.milestone_id, "api.zip")
        self.svc.approve_and_pay_milestone(1, m1.milestone_id, "Stripe")

        self.svc.submit_milestone_deliverable(2, m2.milestone_id, "ui.zip")
        self.svc.approve_and_pay_milestone(1, m2.milestone_id, "JazzCash")

        users = self.svc.list_users()
        projects = self.svc.list_projects()
        payments = self.svc.get_payment_audit_logs(admin_id=4)

        self.assertGreaterEqual(len(users), 4)
        self.assertEqual(len(projects), 1)
        gateways = {p.gateway for p in payments}
        self.assertEqual(gateways, {"Stripe", "JazzCash"})

    def test_tc12_twenty_service_calls_under_300ms(self) -> None:
        """TC-12: 20 consecutive service calls each complete under 300 ms."""
        durations_ms: list[float] = []
        for i in range(20):
            t0 = time.perf_counter()
            if i % 4 == 0:
                self.svc.list_users()
            elif i % 4 == 1:
                self.svc.list_projects(status="Open")
            elif i % 4 == 2:
                self.svc.get_notifications(1)
            else:
                self.svc.get_payment_audit_logs(admin_id=4)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            durations_ms.append(elapsed_ms)
            self.assertLess(elapsed_ms, 300.0, f"Call {i} took {elapsed_ms:.2f} ms")

        avg_ms = sum(durations_ms) / len(durations_ms)
        max_ms = max(durations_ms)
        print(f"[TC-12 Latency] 20 calls -> avg={avg_ms:.2f} ms, max={max_ms:.2f} ms")

    def test_tc13_stripe_payout_converts_usd_to_cents_and_logs_receipt(self) -> None:
        """TC-13: Stripe payout converts USD to integer cents and persists payment receipt."""
        proposal = self.svc.submit_proposal(2, 1, 123.45, "Proposal")
        self.svc.accept_proposal(1, proposal.proposal_id)
        ms = self.svc.create_milestone(1, 1, "Stripe Delivery", "API", 123.45, "2026-12-31")
        self.svc.submit_milestone_deliverable(2, ms.milestone_id, "https://github.com/repo")

        paid_ms, receipt = self.svc.approve_and_pay_milestone(1, ms.milestone_id, "Stripe")
        self.assertEqual(paid_ms.status, "Approved & Paid")
        self.assertEqual(receipt.gateway, "Stripe")
        self.assertEqual(receipt.amount_usd, 123.45)
        self.assertEqual(receipt.converted_amount, "12345 USD cents")
        self.assertTrue(receipt.transaction_ref.startswith("ch_"))

        audit_logs = self.svc.get_payment_audit_logs(admin_id=4)
        self.assertTrue(
            any(r.transaction_ref == receipt.transaction_ref for r in audit_logs)
        )
