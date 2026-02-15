# Invoice API Documentation

Base URL: `http://localhost:8080`  
Interactive Swagger: `http://localhost:8080/docs`  
OpenAPI JSON: `http://localhost:8080/openapi.json`

## Data Model

Invoice:

```json
{
  "id": "string",
  "amount": 199.99,
  "paid_amount": 0.0,
  "due_date": "2026-01-01",
  "status": "pending"
}
```

`status` values:
- `pending`
- `paid`
- `void`

## 1) Create Invoice

- Method: `POST`
- Path: `/invoices`

Request body:

```json
{
  "amount": 199.99,
  "due_date": "2026-01-01"
}
```

Success response:
- Code: `201`

```json
{
  "id": "a-generated-id"
}
```

Validation errors:
- `422` if amount <= 0 or date format is invalid.
- Example invalid date: `"01-01-2026"` -> `422`.

## 2) List Invoices

- Method: `GET`
- Path: `/invoices`

Success response:
- Code: `200`

```json
[
  {
    "id": "a-generated-id",
    "amount": 199.99,
    "paid_amount": 0.0,
    "due_date": "2026-01-01",
    "status": "pending"
  }
]
```

## 3) Pay Invoice

- Method: `POST`
- Path: `/invoices/{invoice_id}/payments`

Request body:

```json
{
  "amount": 100.0
}
```

Success response:
- Code: `204`
- Empty body

Error responses:
- `404` if invoice does not exist
- `400` for domain errors (e.g., overpayment, paying non-pending invoice)
- `422` for schema validation (amount <= 0)

## 4) Process Overdue Invoices

- Method: `POST`
- Path: `/invoices/process-overdue`

Request body:

```json
{
  "late_fee": 10.5,
  "overdue_days": 10
}
```

Success response:
- Code: `200`

```json
[
  {
    "original_invoice_id": "old-id",
    "replacement_invoice_id": "new-id"
  }
]
```

Behavior:
- For each overdue `pending` invoice:
  - If unpaid (`paid_amount == 0`):
    - original status -> `void`
    - replacement amount = `amount + late_fee`
  - If partially paid (`paid_amount > 0`):
    - original status -> `paid`
    - replacement amount = `(amount - paid_amount) + late_fee`
- Replacement due date = `today + overdue_days`.

Validation errors:
- `422` if `late_fee < 0` or `overdue_days < 0`.

## Configuration Errors

Environment variable `STORAGE_BACKEND` supports:
- `memory`
- `database`

If another value is provided, app startup fails with:
- `invalid STORAGE_BACKEND; use 'memory' or 'database'`

## Rounding Behavior

- Invoice amounts are normalized to 2 decimals in service layer.
- Example: `10.999` is stored/listed as `11.0`.

## Example API Run

Create:

```bash
curl -s -X POST http://localhost:8080/invoices \
  -H "Content-Type: application/json" \
  -d '{"amount":199.99,"due_date":"2026-01-01"}'
```

List:

```bash
curl -s http://localhost:8080/invoices
```

Pay:

```bash
curl -i -X POST http://localhost:8080/invoices/<id>/payments \
  -H "Content-Type: application/json" \
  -d '{"amount":100}'
```

Process overdue:

```bash
curl -s -X POST http://localhost:8080/invoices/process-overdue \
  -H "Content-Type: application/json" \
  -d '{"late_fee":10.5,"overdue_days":10}'
```
