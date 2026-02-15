from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from app.models import Invoice


class InvoiceRepository(Protocol):
    # Store or update an invoice aggregate.
    def save(self, invoice: Invoice) -> None: ...

    # Fetch an invoice by id, if present.
    def get(self, invoice_id: str) -> Invoice | None: ...

    # Return all invoices.
    def list_all(self) -> Iterable[Invoice]: ...


class InMemoryInvoiceRepository:
    def __init__(self) -> None:
        # Storage keyed by invoice id; easy to replace with a DB implementation.
        self._invoices: dict[str, Invoice] = {}

    def save(self, invoice: Invoice) -> None:
        # Upsert behavior keeps write-path simple for this assignment.
        self._invoices[invoice.id] = invoice

    def get(self, invoice_id: str) -> Invoice | None:
        # Return None when not found to let service layer decide error semantics.
        return self._invoices.get(invoice_id)

    def list_all(self) -> Iterable[Invoice]:
        # Return values view so callers can iterate over all stored invoices.
        return self._invoices.values()
