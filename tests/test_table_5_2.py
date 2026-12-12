"""Table 5.2 core verification tests for FPMS (unittest, temp SQLite DB)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fpms.patterns.adapter import get_payment_adapter
from fpms.services.fpms_service import AuthorizationError, FPMSService


class TestTable52(unittest.TestCase):
    """Core unit and integration test cases (Table 5.2)."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.svc = FPMSService(db_path=Path(self.tmp.name) / "test_table_5_2.db", seed=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_user_factory_and_auth(self) -> None:
        u = self.svc.register_user("Test Dev", "dev@fpms.io", "Freelancer", "Python", "pass123")
        self.assertEqual(u.role, "Freelancer")
        auth = self.svc.authenticate_user("dev@fpms.io", "pass123")
        self.assertEqual(auth.user_id, u.user_id)

    def test_02_rbac_enforcement(self) -> None:
        with self.assertRaises(AuthorizationError):
            self.svc.post_project(2, "Unauthorized", "Desc", 500.0)

    def test_03_proposal_accept_auto_reject(self) -> None:
        p1 = self.svc.submit_proposal(2, 1, 1600.0, "Ali bid")
        p2 = self.svc.submit_proposal(3, 1, 1700.0, "Zainab bid")
        proj = self.svc.accept_proposal(1, p1.proposal_id)
        self.assertEqual(proj.status, "In Progress")
        props = self.svc.list_project_proposals(1)
        self.assertEqual({p.proposal_id: p.status for p in props}[p2.proposal_id], "Rejected")

    def test_04_milestone_revision_and_jazzcash_payout(self) -> None:
        p1 = self.svc.submit_proposal(2, 1, 1600.0, "Ali bid")
        self.svc.accept_proposal(1, p1.proposal_id)
        ms = self.svc.create_milestone(1, 1, "MVP", "Core app", 100.0, "2026-12-31")
        self.svc.submit_milestone_deliverable(2, ms.milestone_id, "https://github.com/demo")
        rev = self.svc.request_milestone_revision(1, ms.milestone_id, "Add docs")
        self.assertEqual(rev.status, "Pending")
        self.svc.submit_milestone_deliverable(2, ms.milestone_id, "https://github.com/demo-v2")
        paid_ms, receipt = self.svc.approve_and_pay_milestone(1, ms.milestone_id, "JazzCash")
        self.assertEqual(paid_ms.status, "Approved & Paid")
        self.assertEqual(receipt.converted_amount, "PKR 27,850.00")
        self.assertEqual(self.svc.get_project(1).status, "Completed")

    def test_05_stripe_adapter_cents_conversion(self) -> None:
        adapter = get_payment_adapter("Stripe")
        receipt = adapter.process_payment(42.50, 1, 1, 1, 2)
        self.assertEqual(receipt.converted_amount, "4250 USD cents")

    def test_06_observer_notifications(self) -> None:
        self.svc.submit_proposal(2, 1, 1500.0, "Proposal")
        notes = self.svc.get_notifications(1)
        self.assertTrue(any(n["event_type"] == "PROPOSAL_SUBMITTED" for n in notes))
