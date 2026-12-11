# PaySplit API

PaySplit is a backend API for automating salary allocation, savings, and
beneficiary transfers.

Users can create wallets, add beneficiaries, configure salary split rules, and
automatically allocate incoming salary payments.

## Features

- User authentication with Supabase.
- User profile and wallet management.
- Beneficiary management.
- Fixed-amount and percentage-based salary split rules.
- Automatic salary allocation when a confirmed salary payment is received.
- Manual split execution.
- BVN and liveness verification through Dojah.
- Reserved salary collection accounts through Monnify.
- Bank account validation and beneficiary transfers.
- Webhook processing for payment and disbursement events.
- Ledger-based recording of financial movements.
- PostgreSQL database with Alembic migrations.

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- Alembic
- Pydantic
- Supabase
- Dojah
- Monnify
- Pytest

## Project Structure

```text
paysplit/
├── api/
├── core/
├── migrations/
├── models/
├── schemas/
├── services/
├── tests/
├── main.py
├── requirements.txt
└── alembic.ini
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Idogzy/paysplit.git
cd paysplit
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a guide. Add
your database, Supabase, Dojah, and Monnify credentials.

### 5. Run database migrations

```bash
alembic upgrade head
```

### 6. Start the API

```bash
uvicorn main:app --reload
```

The API will be available at:

<http://127.0.0.1:8000>

Interactive API documentation:

<http://127.0.0.1:8000/docs>

Alternative API documentation:

<http://127.0.0.1:8000/redoc>

## Running Tests

Run the test suite with:

```bash
python -m pytest -q
```

## Salary Allocation Approach

PaySplit processes confirmed salary payments received into a user's reserved
salary collection account.

Active split rules are evaluated in ascending priority order. Fixed allocations
use their configured amount, while percentage allocations are calculated against
the original salary amount.

Each allocation is checked against the remaining available amount. Rules that
cannot be fulfilled are skipped, and the remaining salary is retained in the
collection account.

Wallet allocations are recorded as internal ledger movements. Beneficiary
payments are handled as external transfers through the payment provider.

## Financial Integrity

The application uses ledger entries to record financial movements and maintain
an auditable history.

Provider references and idempotency keys help prevent duplicate processing.
Webhook events are used to reconcile payment and disbursement outcomes.

## Third-Party Integrations

- Supabase: Authentication and user identity.
- Dojah: BVN and liveness verification.
- Monnify: Reserved account creation, bank account validation, and disbursement
  processing.

Provider credentials and sandbox or production settings must be configured
separately.

## Current Limitations

This project is under development. External provider operations depend on
provider account approval, credentials, and configuration.

The current automated test suite covers salary allocation logic. Provider
integrations and other application workflows require further testing before
production use.

## License

No license has been specified yet.
