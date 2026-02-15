from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Response, status

from app.repository import InMemoryInvoiceRepository, InvoiceRepository
from app.schemas import (
    CreateInvoiceRequest,
    CreateInvoiceResponse,
    CreatePaymentRequest,
    InvoiceResponse,
    ProcessOverdueRequest,
    ProcessOverdueResult,
)
from app.service import InvoiceService

# FastAPI app entrypoint.
app = FastAPI(title="Invoice API", version="1.0.0")
# Service instance is initialized at startup based on selected backend.
service: InvoiceService | None = None


def _build_repository() -> InvoiceRepository:
    # Switch between non-DB and DB-backed storage.
    storage_backend = os.getenv("STORAGE_BACKEND", "database").strip().lower()
    if storage_backend == "memory":
        return InMemoryInvoiceRepository()
    if storage_backend == "database":
        from app.db_repository import DatabaseInvoiceRepository

        return DatabaseInvoiceRepository()
    raise RuntimeError("invalid STORAGE_BACKEND; use 'memory' or 'database'")


@app.on_event("startup")
def create_tables() -> None:
    global service
    repository = _build_repository()
    service = InvoiceService(repository)

    # Ensure required tables exist only when database backend is selected.
    if os.getenv("STORAGE_BACKEND", "database").strip().lower() == "database":
        from app.db import Base, engine

        Base.metadata.create_all(bind=engine)


@app.post(
    "/invoices",
    response_model=CreateInvoiceResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_invoice(payload: CreateInvoiceRequest) -> CreateInvoiceResponse:
    """
    Create a new invoice.

    Input:
    - amount: positive monetary value
    - due_date: invoice due date (YYYY-MM-DD)

    Output:
    - 201 with generated invoice id
    """
    if service is None:
        raise HTTPException(status_code=500, detail="service not initialized")
    # Delegate creation and return only generated id as requested by assignment.
    invoice = service.create_invoice(amount=payload.amount, due_date=payload.due_date)
    return CreateInvoiceResponse(id=invoice.id)


@app.get("/invoices", response_model=list[InvoiceResponse])
def list_invoices() -> list[InvoiceResponse]:
    """
    Return all invoices currently stored by the selected backend.

    Output:
    - 200 with list of invoice objects containing amount, paid_amount,
      due_date, and current status.
    """
    if service is None:
        raise HTTPException(status_code=500, detail="service not initialized")
    # Return a full projection of stored invoices.
    return [InvoiceResponse.from_domain(item) for item in service.list_invoices()]


@app.post("/invoices/{invoice_id}/payments", status_code=status.HTTP_204_NO_CONTENT)
def pay_invoice(invoice_id: str, payload: CreatePaymentRequest) -> Response:
    """
    Apply a payment to a specific invoice.

    Input:
    - invoice_id: target invoice identifier
    - amount: positive payment amount

    Behavior:
    - updates paid_amount
    - sets status to 'paid' when fully settled

    Output:
    - 204 on success (no body)
    - 404 if invoice is not found
    - 400 for domain rule violations (e.g., overpayment, non-pending invoice)
    """
    if service is None:
        raise HTTPException(status_code=500, detail="service not initialized")
    try:
        # Apply payment to the requested invoice.
        service.pay_invoice(invoice_id, payload.amount)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except KeyError as exc:
        # Map domain not-found to HTTP 404.
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        # Map domain validation failures to HTTP 400.
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/invoices/process-overdue", response_model=list[ProcessOverdueResult])
def process_overdue(payload: ProcessOverdueRequest) -> list[ProcessOverdueResult]:
    """
    Process all overdue pending invoices in one batch.

    Input:
    - late_fee: fee to add when rolling over overdue balance
    - overdue_days: threshold to consider invoice overdue, and offset
      for replacement invoice due date

    Behavior:
    - unpaid overdue invoice: original -> void, replacement created
    - partially paid overdue invoice: original -> paid, replacement created

    Output:
    - 200 with list mapping original invoice ids to replacement ids
    - 400 for invalid domain values
    """
    if service is None:
        raise HTTPException(status_code=500, detail="service not initialized")
    try:
        # Batch process overdue invoices using request parameters.
        result = service.process_overdue(
            late_fee=payload.late_fee,
            overdue_days=payload.overdue_days,
        )
    except ValueError as exc:
        # Reject invalid processing inputs.
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Return id mappings of transitioned invoices and their replacements.
    return [
        ProcessOverdueResult(
            original_invoice_id=item.original_invoice_id,
            replacement_invoice_id=item.replacement_invoice_id,
        )
        for item in result
    ]
