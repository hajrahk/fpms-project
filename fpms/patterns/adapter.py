"""Structural Pattern: Adapter for unifying Stripe and JazzCash payment gateways."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any

from fpms.models.entities import PaymentReceipt


class PaymentProcessor(ABC):
    """Target interface expected by FPMSService for milestone payouts."""

    @abstractmethod
    def process_payment(
        self,
        amount_usd: float,
        milestone_id: int,
        project_id: int,
        payer_id: int,
        payee_id: int,
    ) -> PaymentReceipt:
        """Execute a payment and return a standardized PaymentReceipt."""


class StripeAPI:
    """External Stripe SDK expecting integer cents."""

    def charge_card(self, amount_cents: int, currency: str = "usd") -> dict[str, Any]:
        if amount_cents <= 0:
            raise ValueError("Stripe charge amount_cents must be positive.")
        return {
            "id": f"ch_{uuid.uuid4().hex[:12]}",
            "status": "succeeded",
            "amount_cents": amount_cents,
            "currency": currency.upper(),
        }


class JazzCashAPI:
    """External JazzCash API expecting PKR transfers."""

    USD_TO_PKR_RATE = 278.50

    def send_pkr_transfer(self, pkr_amount: float) -> dict[str, Any]:
        if pkr_amount <= 0:
            raise ValueError("JazzCash PKR amount must be positive.")
        return {
            "txn_ref": f"JC-{uuid.uuid4().hex[:10].upper()}",
            "response_code": "000",
            "pkr_amount": round(pkr_amount, 2),
        }


class StripePaymentAdapter(PaymentProcessor):
    """Adapts StripeAPI.charge_card (cents) to PaymentProcessor (USD)."""

    def __init__(self, stripe_api: StripeAPI | None = None) -> None:
        self._api = stripe_api or StripeAPI()

    def process_payment(
        self,
        amount_usd: float,
        milestone_id: int,
        project_id: int,
        payer_id: int,
        payee_id: int,
    ) -> PaymentReceipt:
        amount_cents = int(round(amount_usd * 100))
        res = self._api.charge_card(amount_cents=amount_cents, currency="usd")
        return PaymentReceipt(
            payment_id=None,
            milestone_id=milestone_id,
            project_id=project_id,
            payer_id=payer_id,
            payee_id=payee_id,
            gateway="Stripe",
            amount_usd=round(amount_usd, 2),
            converted_amount=f"{amount_cents} USD cents",
            transaction_ref=res["id"],
            status="Completed" if res.get("status") == "succeeded" else "Failed",
        )


class JazzCashPaymentAdapter(PaymentProcessor):
    """Adapts JazzCashAPI.send_pkr_transfer (PKR @ 278.50) to PaymentProcessor (USD)."""

    def __init__(self, jazzcash_api: JazzCashAPI | None = None) -> None:
        self._api = jazzcash_api or JazzCashAPI()

    def process_payment(
        self,
        amount_usd: float,
        milestone_id: int,
        project_id: int,
        payer_id: int,
        payee_id: int,
    ) -> PaymentReceipt:
        pkr_amount = round(amount_usd * JazzCashAPI.USD_TO_PKR_RATE, 2)
        res = self._api.send_pkr_transfer(pkr_amount=pkr_amount)
        return PaymentReceipt(
            payment_id=None,
            milestone_id=milestone_id,
            project_id=project_id,
            payer_id=payer_id,
            payee_id=payee_id,
            gateway="JazzCash",
            amount_usd=round(amount_usd, 2),
            converted_amount=f"PKR {pkr_amount:,.2f}",
            transaction_ref=res["txn_ref"],
            status="Completed" if res.get("response_code") == "000" else "Failed",
        )


def get_payment_adapter(gateway_name: str) -> PaymentProcessor:
    """Resolve the PaymentProcessor adapter by gateway name."""
    normalized = gateway_name.strip().lower()
    if normalized == "stripe":
        return StripePaymentAdapter()
    if normalized == "jazzcash":
        return JazzCashPaymentAdapter()
    raise ValueError(f"Unsupported payment gateway '{gateway_name}'. Use 'Stripe' or 'JazzCash'.")
