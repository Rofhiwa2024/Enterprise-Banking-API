# Enterprise Banking API

A FastAPI service for user registration, JWT authentication, account balances,
peer-to-peer transfers, transaction history, and double-entry ledger reporting.
Local development uses SQLite; Docker Compose uses PostgreSQL.

## Requirements

- Python 3.10+
- pip and venv support
- Docker Compose (optional, for PostgreSQL)

## Local setup

Run all commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Set `SECRET_KEY` in `.env` to a randomly generated value of at least 32
characters. For example:

```bash
python -c 'import secrets; print(secrets.token_urlsafe(48))'
```

The local `.env.example` uses SQLite. Start the API with:

```bash
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; OpenAPI documentation is at
`/docs`. `scripts/setup.sh` and `scripts/setup.ps1` provide equivalent
environment setup and preserve an existing `.env`.

## Docker Compose

Copy `.env.example` to `.env`, set a non-empty `SECRET_KEY` and a strong
`POSTGRES_PASSWORD`, then start development services:

```bash
docker compose up --build
```

The development Compose file exposes the API on port 8000 and enables reload.
The production Compose file only publishes HTTP port 80 through Nginx. Nginx
does not terminate TLS; configure TLS at an upstream load balancer or add a
certificate-managed HTTPS proxy before exposing the service publicly.

## Repository layout

```text
app/          FastAPI application, models, authentication, and routes
pipelines/    Redacted exports and ledger reconciliation CLI
scripts/      Local setup and legacy database migration
tests/        Isolated API, ledger, export, and migration tests
```

## API

| Method | Path | Purpose | Authentication |
|---|---|---|---|
| POST | `/api/auth/register` | Register a user and create a starter account | No |
| POST | `/api/auth/login` | Return an access token | No |
| GET | `/api/banking/balance` | Get the current user's account balance | Bearer token |
| POST | `/api/banking/transfer` | Transfer funds to another user | Bearer token |
| GET | `/api/banking/transactions` | List transactions involving the current user | Bearer token |
| GET | `/api/banking/transactions/{transaction_ref}` | Get an involved transaction | Bearer token |

Transfers accept a positive finite decimal amount and require matching account
currencies. Supply an optional `Idempotency-Key` header (8-128 characters) to
make retries return the original transaction instead of applying it again.
Reusing a key for a different transfer returns HTTP 409. Existing clients that
omit the header continue to work, but those requests are not retry-idempotent.

Balances and transaction amounts are stored as `Numeric(18, 2)`. Transfers
conditionally debit the sender inside the same database transaction that
credits the receiver and appends the two ledger legs. The conditional update
protects the balance check against concurrent debits on PostgreSQL and SQLite.

## Ledger and data pipelines

`ledger_entries` stores debit and credit legs for each transfer. Account
registration also writes a balanced opening entry against a system-side
(`account_id = null`) leg. Ledger entries are append-only in application code.

Run either data export format or reconciliation from the repository root:

```bash
make export
make export-csv
make reconcile
```

Exports include ledger and account snapshots, mask account numbers, and omit
user names, emails, password hashes, and idempotency keys. Generated files go
under `data/exports/`, which is ignored by Git. Reconciliation checks ledger
debit/credit totals, paired legs, transaction correspondence, idempotency
uniqueness, and ledger-derived account balances. It writes a JSON report and
returns a non-zero exit status if discrepancies are found.

## Tests

Run:

```bash
make test
```

Each test uses a temporary SQLite database and does not touch the configured
development database.

## Configuration and security

- `SECRET_KEY` is mandatory and must be at least 32 characters. Known insecure
  placeholder values are rejected during application import/startup.
- `ALGORITHM` supports HS256, HS384, or HS512; token expiration must be positive.
- `ALLOWED_ORIGINS` is a comma-separated allowlist. Wildcard origins disable
  credentialed CORS.
- Never commit `.env`, database files, or generated exports.

The application creates missing tables at startup. `create_all` does not
migrate an existing database from the previous schema. Before upgrading an
existing database, stop the API, back it up, configure `DATABASE_URL`, and run:

```bash
python -m scripts.migrate_legacy
```

The migration adds legacy idempotency keys, converts PostgreSQL monetary
columns to `NUMERIC(18, 2)`, backfills the double-entry ledger and opening
balances, and verifies the result. It can also initialize an empty database.
It stops for non-completed legacy transactions, negative inferred opening
balances, or inconsistent existing ledger data so these cases can be reviewed
instead of silently rewritten.
