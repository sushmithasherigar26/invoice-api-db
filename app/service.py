from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from app.models import MONEY_QUANT, Invoice, InvoiceStatus
from app.repository import InvoiceRepository


@dataclass(frozen=True)
class OverdueResult:
    # Original invoice transitioned during processing.
    original_invoice_id: str
    # Newly created replacement invoice.
    replacement_invoice_id: str


class InvoiceService:
    def __init__(self, repository: InvoiceRepository) -> None:
        # Repository abstraction keeps domain logic decoupled from persistence.
        self.repository = repository

    def create_invoice(self, amount: Decimal | float | int, due_date: date) -> Invoice:
        normalized_amount = self._to_money(amount)
        # Domain guard: invoice must have a positive amount.
        if normalized_amount <= Decimal("0"):
            raise ValueError("amount must be positive")

        # Create a pending invoice with normalized currency precision.
        invoice = Invoice(
            id=self._next_id(),
            amount=normalized_amount,
            due_date=due_date,
        )
        # Persist and return the created aggregate.
        self.repository.save(invoice)
        return invoice

    def list_invoices(self) -> list[Invoice]:
        # Return an eager list for stable iteration by callers.
        return list(self.repository.list_all())

    def pay_invoice(self, invoice_id: str, amount: Decimal | float | int) -> Invoice:
        # Enforce explicit not-found handling at service level.
        invoice = self.repository.get(invoice_id)
        if invoice is None:
            raise KeyError("invoice not found")

        # Delegate invariant checks to the entity, then persist updated state.
        invoice.apply_payment(self._to_money(amount))
        self.repository.save(invoice)
        return invoice

    def process_overdue(
        self,
        late_fee: Decimal | float | int,
        overdue_days: int,
        processing_date: date | None = None,
    ) -> list[OverdueResult]:
        normalized_late_fee = self._to_money(late_fee)
        # Validate command inputs before running the batch operation.
        if normalized_late_fee < Decimal("0"):
            raise ValueError("late_fee cannot be negative")
        if overdue_days < 0:
            raise ValueError("overdue_days cannot be negative")

        # Process against an explicit date for testability; default to "today".
        now = processing_date or date.today()
        processed: list[OverdueResult] = []

        # Iterate over a snapshot because we create invoices during iteration.
        for invoice in list(self.repository.list_all()):
            # Ignore anything that is not currently overdue.
            if not invoice.is_overdue(now, overdue_days):
                continue

            # Partial payment means close original as paid and roll remaining balance.
            if invoice.paid_amount > Decimal("0"):
                invoice.status = InvoiceStatus.PAID
                carry_amount = invoice.remaining_amount + normalized_late_fee
            # Unpaid overdue invoice is voided and full amount rolls forward.
            else:
                invoice.status = InvoiceStatus.VOID
                carry_amount = invoice.amount + normalized_late_fee

            # Save the transitioned original invoice.
            self.repository.save(invoice)

            # Create replacement invoice with configured new due date.
            replacement_invoice = Invoice(
                id=self._next_id(),
                amount=carry_amount.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP),
                due_date=now + timedelta(days=overdue_days),
            )
            self.repository.save(replacement_invoice)

            # Track mapping so API can report what was processed.
            processed.append(
                OverdueResult(
                    original_invoice_id=invoice.id,
                    replacement_invoice_id=replacement_invoice.id,
                )
            )

        return processed

    @staticmethod
    def _next_id() -> str:
        # UUID string keeps identifiers unique without external dependencies.
        return str(uuid4())

    @staticmethod
    def _to_money(value: Decimal | float | int) -> Decimal:
        return Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
