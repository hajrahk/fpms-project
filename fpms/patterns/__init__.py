"""Design patterns package for FPMS."""

from fpms.patterns.adapter import (
    JazzCashAPI,
    JazzCashPaymentAdapter,
    PaymentProcessor,
    StripeAPI,
    StripePaymentAdapter,
    get_payment_adapter,
)
from fpms.patterns.factory import UserFactory
from fpms.patterns.observer import (
    DatabaseNotificationObserver,
    Observer,
    ProjectEventManager,
)

__all__ = [
    "DatabaseNotificationObserver",
    "JazzCashAPI",
    "JazzCashPaymentAdapter",
    "Observer",
    "PaymentProcessor",
    "ProjectEventManager",
    "StripeAPI",
    "StripePaymentAdapter",
    "UserFactory",
    "get_payment_adapter",
]
