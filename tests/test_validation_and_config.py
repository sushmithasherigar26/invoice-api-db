from __future__ import annotations

import importlib
from datetime import date

import pytest
from pydantic import ValidationError

from app.repository import InMemoryInvoiceRepository
from app.schemas import CreateInvoiceRequest, CreatePaymentRequest, ProcessOverdueRequest
from app.service import InvoiceService


def test_create_invoice_invalid_date_format_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        CreateInvoiceRequest(amount=199.99, due_date="01-01-2026")


def test_payment_amount_zero_raises_validation_error() -> None:
    with pytest.raises(ValidationError):
        CreatePaymentRequest(amount=0)


def test_process_overdue_negative_values_raise_validation_error() -> None:
    with pytest.raises(ValidationError):
        ProcessOverdueRequest(late_fee=-1, overdue_days=10)
    with pytest.raises(ValidationError):
        ProcessOverdueRequest(late_fee=1, overdue_days=-1)


def test_create_amount_many_decimals_is_rounded() -> None:
    service = InvoiceService(InMemoryInvoiceRepository())
    invoice = service.create_invoice(10.999, date(2026, 1, 1))
    assert float(invoice.amount) == 11.0


def test_invalid_storage_backend_raises_runtime_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("STORAGE_BACKEND", "invalid-backend")
    import app.main as app_main

    importlib.reload(app_main)
    with pytest.raises(RuntimeError, match="invalid STORAGE_BACKEND"):
        app_main._build_repository()
