from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum

MONEY_QUANT = Decimal("0.01")


class InvoiceStatus(str, Enum):
    # Invoice created and still collectible.
    PENDING = "pending"
    # Invoice fully settled.
    PAID = "paid"
    # Invoice replaced by a rollover invoice during overdue processing.
    VOID = "void"


@dataclass
class Invoice:
    # Unique invoice identifier.
    id: str
    # Total amount owed for this invoice.
    amount: Decimal
    # Date the invoice is due.
    due_date: date
    # Amount collected so far.
    paid_amount: Decimal = field(default_factory=lambda: Decimal("0.00"))
    # Current lifecycle state.
    status: InvoiceStatus = field(default=InvoiceStatus.PENDING)

    def apply_payment(self, payment_amount: Decimal) -> None:
        # Protect invariants before mutating state.
        if payment_amount <= 0:
            raise ValueError("payment amount must be positive")
        if self.status != InvoiceStatus.PENDING:
            raise ValueError("can only pay pending invoices")

        # Validate that the payment does not exceed the remaining amount.
        next_paid_amount = self.paid_amount + payment_amount
        if next_paid_amount > self.amount:
            raise ValueError("payment exceeds remaining amount")

        # Persist rounded monetary amount and close the invoice if fully paid.
        self.paid_amount = next_paid_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
        if self.paid_amount >= self.amount:
            self.status = InvoiceStatus.PAID

    @property
    def remaining_amount(self) -> Decimal:
        # Always return a two-decimal currency value.
        return (self.amount - self.paid_amount).quantize(
            MONEY_QUANT, rounding=ROUND_HALF_UP
        )

    def is_overdue(self, processing_date: date, overdue_days: int) -> bool:
        # Reject invalid input early for predictable behavior.
        if overdue_days < 0:
            raise ValueError("overdue_days cannot be negative")
        # Invoice is overdue when pending and old enough for the configured threshold.
        return self.status == InvoiceStatus.PENDING and (
            processing_date - self.due_date
        ).days >= overdue_days
