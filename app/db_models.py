from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class InvoiceRow(Base):
    __tablename__ = "invoices"

    # UUID string from domain layer.
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    # Currency values stored as exact 2-decimal numeric.
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    # ISO-like date-only value.
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    # Stored as domain enum string values.
    status: Mapped[str] = mapped_column(String(16), nullable=False)
