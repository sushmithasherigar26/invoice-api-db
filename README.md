# Invoice API Assignment

A RESTful API for creating invoices, making payments, and processing overdue invoices. Supports dual storage backends and is designed for clean domain separation and testability.

## Tech stack

- Python 3.12
- FastAPI
- SQLAlchemy
- PostgreSQL
- Pytest
- Configurable storage backend:
  - `memory` (non-DB)
  - `database` (PostgreSQL via `DATABASE_URL`)

## Architecture Overview

- API Layer: Handles request validation, HTTP status mapping, and response schemas.
- Service Layer: Encapsulates all business rules (payments, status transitions, overdue processing).
- Domain Layer: Invoice entity enforces invariants, handles payments, and calculates overdue status.
- Repository Layer: Abstract storage, interchangeable between in-memory and PostgreSQL.


## Assumptions

- `POST /invoices/{id}/payments` accepts partial payments; overpayment is rejected.
- Invoice status transitions:
  - `pending` -> `paid` when fully paid.
  - During overdue processing:
    - unpaid overdue invoice -> `void`, replacement invoice is created.
    - partially paid overdue invoice -> marked `paid`, replacement invoice is created for remaining balance + late fee.
- Overdue logic uses:
  - `processing_date - due_date >= overdue_days`
- Replacement invoice due date is set to:
  - `processing_date + overdue_days`
- Monetary Handling  
  - All amounts stored as Decimal, quantized to two decimal places.
  - Rounded using ROUND_HALF_UP for currency correctness.

## API

### Create invoice

`POST /invoices`

```json
{
  "amount": 199.99,
  "due_date": "2021-09-11"
}
```

Response (`201`):

```json
{
  "id": "..."
}
```

### List invoices

`GET /invoices`

### Pay invoice

`POST /invoices/{id}/payments`

```json
{
  "amount": 159.99
}
```

Response: `204`

### Process overdue invoices

`POST /invoices/process-overdue`

```json
{
  "late_fee": 10.5,
  "overdue_days": 10
}
```

Response: list of invoice rollover actions.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

### Non-DB mode (in-memory)

```bash
export STORAGE_BACKEND=memory
uvicorn app.main:app --reload --port 8080
```

### DB mode with PostgreSQL

```bash
export STORAGE_BACKEND=database
export DATABASE_URL="postgresql+psycopg://invoices_user:invoices_pass@localhost:5432/invoices"
uvicorn app.main:app --reload --port 8080
```

API is available at `http://localhost:8080`.

## Additional Docs

- Manual testcase scenarios: `docs/test-cases.md`
- API document: `docs/api-documentation.md`
- Swagger UI: `http://localhost:8080/docs`

## Run tests

```bash
pytest -q
```

## Run with Docker Compose

Run only one app service at a time (all map to port `8080`):

### Non-DB mode (in-memory)

```bash
docker compose up --build app-memory
```

### DB mode with PostgreSQL

```bash
docker compose up --build postgres app-postgres
```

API will be available at `http://localhost:8080`.
