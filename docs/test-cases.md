# Invoice API Test Scenarios

This document contains end-to-end manual test scenarios for your side validation.

## Pre-setup

1. Start app with PostgreSQL:

```bash
docker compose up --build postgres app-postgres
```

2. Keep base URL:

```bash
BASE_URL="http://localhost:8080"
```

## Scenario 1: Create invoice (happy path)

- Request:

```bash
curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":199.99,"due_date":"2026-01-01"}'
```

- Expected:
  - HTTP `201`
  - Response body has generated `id` (UUID-like string).

## Scenario 2: Create invoice with invalid amount

- Request:

```bash
curl -i -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":0,"due_date":"2026-01-01"}'
```

- Expected:
  - HTTP `422` (validation error from request schema).

## Scenario 3: List invoices

- Request:

```bash
curl -s "$BASE_URL/invoices"
```

- Expected:
  - HTTP `200`
  - JSON array
  - Each item contains `id`, `amount`, `paid_amount`, `due_date`, `status`.

## Scenario 4: Partial payment

1. Create invoice:

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":200,"due_date":"2026-01-01"}' | jq -r .id)
```

2. Pay partially:

```bash
curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":75}'
```

- Expected:
  - HTTP `204`
  - On list call, invoice remains `status: "pending"` and `paid_amount: 75`.

## Scenario 5: Full payment marks paid

1. Create:

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":100,"due_date":"2026-01-01"}' | jq -r .id)
```

2. Pay full:

```bash
curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":100}'
```

- Expected:
  - HTTP `204`
  - On list call, invoice has `status: "paid"` and `paid_amount: 100`.

## Scenario 6: Overpayment blocked

1. Create:

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":100,"due_date":"2026-01-01"}' | jq -r .id)
```

2. Partial payment 40:

```bash
curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":40}'
```

3. Try pay 70 (remaining is 60):

```bash
curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":70}'
```

- Expected:
  - HTTP `400`
  - Error detail says payment exceeds remaining amount.

## Scenario 7: Payment on non-existing invoice

- Request:

```bash
curl -i -X POST "$BASE_URL/invoices/does-not-exist/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":10}'
```

- Expected:
  - HTTP `404`.

## Scenario 8: Process overdue with no eligible invoices

- Request:

```bash
curl -s -X POST "$BASE_URL/invoices/process-overdue" \
  -H "Content-Type: application/json" \
  -d '{"late_fee":10.5,"overdue_days":10}'
```

- Expected:
  - HTTP `200`
  - `[]`.

## Scenario 9: Process overdue for unpaid invoice

1. Create overdue invoice (past date):

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":200,"due_date":"2020-01-01"}' | jq -r .id)
```

2. Process:

```bash
curl -s -X POST "$BASE_URL/invoices/process-overdue" \
  -H "Content-Type: application/json" \
  -d '{"late_fee":10.5,"overdue_days":10}'
```

- Expected:
  - Response includes mapping for original and replacement IDs.
  - Original invoice status becomes `void`.
  - Replacement invoice amount becomes `210.5` and status `pending`.

## Scenario 10: Process overdue for partially paid invoice

1. Create and partially pay:

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":200,"due_date":"2020-01-01"}' | jq -r .id)

curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":75}'
```

2. Process:

```bash
curl -s -X POST "$BASE_URL/invoices/process-overdue" \
  -H "Content-Type: application/json" \
  -d '{"late_fee":10.5,"overdue_days":10}'
```

- Expected:
  - Original becomes `paid`.
  - Replacement amount is `135.5` (`remaining 125 + late_fee 10.5`).
  - Replacement status `pending`.

## Scenario 11: Invalid process-overdue payload

- Request:

```bash
curl -i -X POST "$BASE_URL/invoices/process-overdue" \
  -H "Content-Type: application/json" \
  -d '{"late_fee":-1,"overdue_days":10}'
```

- Expected:
  - HTTP `422` (schema validation).

## Scenario 12: Database-level verification

Connect to postgres:

```bash
docker compose exec postgres psql -U invoices_user -d invoices
```

Run:

```sql
\dt
SELECT id, amount, paid_amount, due_date, status
FROM invoices
ORDER BY due_date, id;
```

Expected:
- Rows reflect API operations (status updates and replacement invoices).

## Scenario 13: Invalid due_date format

- Request:

```bash
curl -i -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":120,"due_date":"01-01-2026"}'
```

- Expected:
  - HTTP `422`.

## Scenario 14: Payment amount as zero

1. Create:

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":120,"due_date":"2026-01-01"}' | jq -r .id)
```

2. Try zero payment:

```bash
curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":0}'
```

- Expected:
  - HTTP `422`.

## Scenario 15: Pay already paid invoice

1. Create and fully pay:

```bash
INV_ID=$(curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":40,"due_date":"2026-01-01"}' | jq -r .id)

curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":40}'
```

2. Pay again:

```bash
curl -i -X POST "$BASE_URL/invoices/$INV_ID/payments" \
  -H "Content-Type: application/json" \
  -d '{"amount":1}'
```

- Expected:
  - HTTP `400`
  - Error detail indicates only pending invoices can be paid.

## Scenario 16: Invalid STORAGE_BACKEND (startup guard)

Run app with invalid backend:

```bash
export STORAGE_BACKEND=invalid
uvicorn app.main:app --port 8080
```

- Expected:
  - startup failure with message like:
    - `invalid STORAGE_BACKEND; use 'memory' or 'database'`

## Scenario 17: Currency rounding check

- Request:

```bash
curl -s -X POST "$BASE_URL/invoices" \
  -H "Content-Type: application/json" \
  -d '{"amount":10.999,"due_date":"2026-01-01"}'
```

- Then list:

```bash
curl -s "$BASE_URL/invoices" | jq
```

- Expected:
  - Stored/listed amount appears rounded to `11.0`.
