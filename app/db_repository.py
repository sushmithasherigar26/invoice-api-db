from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from sqlalchemy import select

from app.db import SessionLocal
from app.db_models import InvoiceRow
from app.models import Invoice, InvoiceStatus


class DatabaseInvoiceRepository:
    # SQL-backed repository implementation.

    def save(self, invoice: Invoice) -> None:
        with SessionLocal() as session:
            row = session.get(InvoiceRow, invoice.id)
            if row is None:
                row = InvoiceRow(id=invoice.id)
                session.add(row)

            row.amount = Decimal(invoice.amount)
            row.paid_amount = Decimal(invoice.paid_amount)
            row.due_date = invoice.due_date
            row.status = invoice.status.value
            session.commit()

    def get(self, invoice_id: str) -> Invoice | None:
        with SessionLocal() as session:
            row = session.get(InvoiceRow, invoice_id)
            if row is None:
                return None
            return self._to_domain(row)

    def list_all(self) -> Iterable[Invoice]:
        with SessionLocal() as session:
            rows = session.scalars(select(InvoiceRow)).all()
            return [self._to_domain(row) for row in rows]

    @staticmethod
    def _to_domain(row: InvoiceRow) -> Invoice:
        return Invoice(
            id=row.id,
            amount=row.amount,
            paid_amount=row.paid_amount,
            due_date=row.due_date,
            status=InvoiceStatus(row.status),
        )
