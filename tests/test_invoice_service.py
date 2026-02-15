from __future__ import annotations

from datetime import date

import pytest

from app.models import InvoiceStatus
from app.repository import InMemoryInvoiceRepository
from app.service import InvoiceService


def test_can_create_and_list_invoice() -> None:
    # Arrange: create service and one invoice.
    service = InvoiceService(InMemoryInvoiceRepository())
    created = service.create_invoice(199.99, date(2021, 9, 11))

    # Act: list all invoices.
    invoices = service.list_invoices()

    # Assert: invoice is present with expected default state.
    assert len(invoices) == 1
    assert invoices[0].id == created.id
    assert invoices[0].status == InvoiceStatus.PENDING
    assert invoices[0].paid_amount == 0


def test_full_payment_marks_invoice_paid() -> None:
    # Arrange.
    service = InvoiceService(InMemoryInvoiceRepository())
    invoice = service.create_invoice(100.0, date(2021, 9, 11))

    # Act.
    updated = service.pay_invoice(invoice.id, 100.0)

    # Assert.
    assert updated.status == InvoiceStatus.PAID
    assert updated.paid_amount == 100.0


def test_payment_above_remaining_is_rejected() -> None:
    # Arrange.
    service = InvoiceService(InMemoryInvoiceRepository())
    invoice = service.create_invoice(100.0, date(2021, 9, 11))
    service.pay_invoice(invoice.id, 40.0)

    # Assert: overpayment is blocked.
    with pytest.raises(ValueError):
        service.pay_invoice(invoice.id, 70.0)


def test_process_overdue_voids_unpaid_and_creates_replacement() -> None:
    # Arrange: unpaid overdue invoice.
    service = InvoiceService(InMemoryInvoiceRepository())
    original = service.create_invoice(200.0, date(2021, 9, 1))

    # Act.
    result = service.process_overdue(
        late_fee=10.0,
        overdue_days=10,
        processing_date=date(2021, 9, 20),
    )

    # Assert: original voided and replacement created with fee.
    assert len(result) == 1
    old = service.repository.get(original.id)
    new = service.repository.get(result[0].replacement_invoice_id)
    assert old is not None
    assert new is not None
    assert old.status == InvoiceStatus.VOID
    assert new.amount == 210.0
    assert new.status == InvoiceStatus.PENDING
    assert new.due_date == date(2021, 9, 30)


def test_process_overdue_marks_partial_as_paid_and_rolls_remaining() -> None:
    # Arrange: partially paid overdue invoice.
    service = InvoiceService(InMemoryInvoiceRepository())
    original = service.create_invoice(200.0, date(2021, 9, 1))
    service.pay_invoice(original.id, 75.0)

    # Act.
    result = service.process_overdue(
        late_fee=10.0,
        overdue_days=10,
        processing_date=date(2021, 9, 20),
    )

    # Assert: original marked paid and only remaining amount rolls forward.
    assert len(result) == 1
    old = service.repository.get(original.id)
    new = service.repository.get(result[0].replacement_invoice_id)
    assert old is not None
    assert new is not None
    assert old.status == InvoiceStatus.PAID
    assert new.amount == 135.0
    assert new.status == InvoiceStatus.PENDING


def test_only_overdue_pending_invoices_are_processed() -> None:
    # Arrange: mix of overdue, not-overdue, and already-paid invoices.
    service = InvoiceService(InMemoryInvoiceRepository())
    overdue = service.create_invoice(100.0, date(2021, 9, 1))
    _not_overdue = service.create_invoice(80.0, date(2021, 9, 15))
    already_paid = service.create_invoice(50.0, date(2021, 9, 1))
    service.pay_invoice(already_paid.id, 50.0)

    # Act.
    result = service.process_overdue(
        late_fee=10.0,
        overdue_days=10,
        processing_date=date(2021, 9, 20),
    )

    # Assert: only pending overdue invoice is processed.
    assert len(result) == 1
    assert result[0].original_invoice_id == overdue.id


def test_cannot_pay_already_paid_invoice() -> None:
    # Arrange.
    service = InvoiceService(InMemoryInvoiceRepository())
    invoice = service.create_invoice(100.0, date(2021, 9, 11))
    service.pay_invoice(invoice.id, 100.0)

    # Assert.
    with pytest.raises(ValueError, match="can only pay pending invoices"):
        service.pay_invoice(invoice.id, 1.0)


def test_cannot_pay_void_invoice() -> None:
    # Arrange: create unpaid overdue invoice and process it to void.
    service = InvoiceService(InMemoryInvoiceRepository())
    invoice = service.create_invoice(120.0, date(2021, 9, 1))
    service.process_overdue(
        late_fee=10.0,
        overdue_days=10,
        processing_date=date(2021, 9, 20),
    )

    # Assert.
    with pytest.raises(ValueError, match="can only pay pending invoices"):
        service.pay_invoice(invoice.id, 5.0)


def test_create_invoice_rejects_non_positive_amount() -> None:
    service = InvoiceService(InMemoryInvoiceRepository())

    with pytest.raises(ValueError, match="amount must be positive"):
        service.create_invoice(0, date(2021, 9, 11))


def test_process_overdue_rejects_negative_values() -> None:
    service = InvoiceService(InMemoryInvoiceRepository())

    with pytest.raises(ValueError, match="late_fee cannot be negative"):
        service.process_overdue(
            late_fee=-1.0,
            overdue_days=10,
            processing_date=date(2021, 9, 20),
        )
    with pytest.raises(ValueError, match="overdue_days cannot be negative"):
        service.process_overdue(
            late_fee=1.0,
            overdue_days=-1,
            processing_date=date(2021, 9, 20),
        )
