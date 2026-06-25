# 🏦 Enterprise Banking API
Created by Rofhiwa Mahlare
A secure, developer-friendly REST API for managing user accounts, balances, and money transfers. This project is built with FastAPI and SQLAlchemy and provides JWT-based authentication, account management, and transaction history for a simple banking workflow.

## ✨ Project Overview

The Enterprise Banking API is a backend service designed to support core banking actions such as:

- User registration and authentication
- Account creation for new users
- Balance inquiry
- Peer-to-peer fund transfers
- Transaction history and lookup by reference

It is ideal for learning, prototyping, or extending into a larger fintech platform.

## 🛠️ Tech Stack

- Python 3.10+
- FastAPI
- SQLAlchemy
- Pydantic
- JWT authentication via python-jose
- Password hashing via Passlib + bcrypt
- SQLite by default (easy local development)

## 📁 Project Structure

```text
banking-api/
├── app/
│   ├── auth.py
│   ├── database.py
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   └── routes/
│       ├── auth.py
│       └── banking.py
├── requirements.txt
├── send_request.py
└── README.md
```

## 🚀 Installation

### 1) Prerequisites

Make sure you have:

- Python 3.10 or newer
- pip
- Virtual environment support

### 2) Clone the Repository

```bash
git clone <your-repo-url>
cd banking-api
```

### 3) Create and Activate a Virtual Environment

On Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 4) Install Dependencies

```bash
pip install -r requirements.txt
```

### 5) Configure Environment Variables

Create a `.env` file in the project root:

```env
SECRET_KEY=change-this-to-a-long-random-secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
DATABASE_URL=sqlite:///./banking.db
```

### 6) Run the Application

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at:

- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

## 📚 API Documentation

All routes are grouped under the following base paths:

- Authentication: `/api/auth`
- Banking: `/api/banking`

### Base Endpoints

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| GET | `/` | Welcome message and endpoint overview | No |
| GET | `/health` | Health check | No |

### Authentication Endpoints

#### 1. Register a User

- Method: `POST`
- Endpoint: `/api/auth/register`
- Description: Creates a new user and automatically assigns a starter account.

Request body:

```json
{
  "email": "jane.doe@example.com",
  "username": "jane_doe",
  "full_name": "Jane Doe",
  "password": "StrongPass123"
}
```

Response:

```json
{
  "id": 1,
  "email": "jane.doe@example.com",
  "username": "jane_doe",
  "full_name": "Jane Doe",
  "is_active": true,
  "created_at": "2026-06-25T00:00:00Z"
}
```

Example:

```bash
curl -X POST "http://127.0.0.1:8000/api/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"email":"jane.doe@example.com","username":"jane_doe","full_name":"Jane Doe","password":"StrongPass123"}'
```

#### 2. Log In

- Method: `POST`
- Endpoint: `/api/auth/login`
- Description: Authenticates the user and returns a JWT access token.

Form data:

```text
username=jane_doe
password=StrongPass123
```

Response:

```json
{
  "access_token": "<jwt-token>",
  "token_type": "bearer"
}
```

Example:

```bash
curl -X POST "http://127.0.0.1:8000/api/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=jane_doe&password=StrongPass123"
```

### Banking Endpoints

#### 3. Get Account Balance

- Method: `GET`
- Endpoint: `/api/banking/balance`
- Description: Returns the authenticated user’s account balance.
- Auth required: Yes

Example:

```bash
curl -X GET "http://127.0.0.1:8000/api/banking/balance" \
  -H "Authorization: Bearer <token>"
```

#### 4. Transfer Funds

- Method: `POST`
- Endpoint: `/api/banking/transfer`
- Description: Transfers an amount from the current user to another user.
- Auth required: Yes

Request body:

```json
{
  "receiver_username": "john_doe",
  "amount": 25.5,
  "description": "Dinner reimbursement"
}
```

Response:

```json
{
  "transaction_reference": "TXNABC123",
  "sender_account": "ACC123456",
  "receiver_account": "ACC654321",
  "amount": 25.5,
  "currency": "USD",
  "description": "Dinner reimbursement",
  "status": "COMPLETED",
  "timestamp": "2026-06-25T00:00:00Z"
}
```

Example:

```bash
curl -X POST "http://127.0.0.1:8000/api/banking/transfer" \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"receiver_username":"john_doe","amount":25.5,"description":"Dinner reimbursement"}'
```

#### 5. Get Transaction History

- Method: `GET`
- Endpoint: `/api/banking/transactions`
- Description: Returns recent transactions for the current user.
- Auth required: Yes

Query parameters:

- `limit` (optional, default: `50`)

Example:

```bash
curl -X GET "http://127.0.0.1:8000/api/banking/transactions?limit=20" \
  -H "Authorization: Bearer <token>"
```

#### 6. Get Transaction by Reference

- Method: `GET`
- Endpoint: `/api/banking/transactions/{transaction_ref}`
- Description: Retrieves a specific transaction if the authenticated user is involved.
- Auth required: Yes

Example:

```bash
curl -X GET "http://127.0.0.1:8000/api/banking/transactions/TXNABC123" \
  -H "Authorization: Bearer <token>"
```

## 🗄️ Database Schema

### Users

```text
+----+------------------+-------------------+----------------------+----------------+-----------+---------------------+
| id | email            | username          | hashed_password      | full_name     | is_active | created_at          |
+----+------------------+-------------------+----------------------+----------------+-----------+---------------------+
| PK | UNIQUE           | UNIQUE            | NOT NULL             | NOT NULL      | bool      | timestamp           |
+----+------------------+-------------------+----------------------+----------------+-----------+---------------------+
```

### Accounts

```text
+----+----------------+---------+---------+----------+-----------+---------------------+
| id | account_number | user_id | balance | currency | is_active | created_at          |
+----+----------------+---------+---------+----------+-----------+---------------------+
| PK | UNIQUE         | FK -> users.id | float | string | bool | timestamp |
+----+----------------+---------+---------+----------+-----------+---------------------+
```

### Transactions

```text
+----+----------------------+----------+-------------+--------------------+----------------------+--------+----------+-----------+---------------------+
| id | transaction_reference | sender_id| receiver_id | sender_account_id | receiver_account_id | amount | currency | status   | created_at          |
+----+----------------------+----------+-------------+--------------------+----------------------+--------+----------+-----------+---------------------+
| PK | UNIQUE               | FK -> users.id | FK -> users.id | FK -> accounts.id | FK -> accounts.id | float | string | string | timestamp |
+----+----------------------+----------+-------------+--------------------+----------------------+--------+----------+-----------+---------------------+
```

### Relationships

```text
User 1---* Account
User 1---* Transaction (as sender)
User 1---* Transaction (as receiver)
Account 1---* Transaction (as sender account)
Account 1---* Transaction (as receiver account)
```

## 🔐 Security Features

The current implementation includes several security controls:

- Password hashing with bcrypt
- JWT-based authentication with expiration
- Input validation for emails, usernames, passwords, and transfer amounts
- Authentication checks for protected routes
- Protection against self-transfers
- Account ownership checks for transaction access
- CORS middleware configuration

### Production Recommendations

For production deployment, consider adding:

- Rate limiting
- Refresh tokens
- 2-factor authentication
- Centralized logging and monitoring
- HTTPS/TLS termination
- Secret management via environment variables or vaults

## ⚠️ Error Handling Guide

The API returns consistent JSON error responses with a `detail` field.

### Common HTTP Status Codes

| Status | Meaning | Typical Cause |
|---|---|---|
| 400 | Bad Request | Invalid request payload, self-transfer, insufficient funds |
| 401 | Unauthorized | Missing or invalid JWT |
| 404 | Not Found | User, account, or transaction not found |
| 422 | Unprocessable Entity | Validation errors in request body |

### Example Error Response

```json
{
  "detail": "Insufficient funds for this transfer"
}
```

## 🧪 Testing

This repository currently does not include a dedicated automated test suite, but the API can be smoke-tested manually.

### Manual Test Flow

1. Register a new user.
2. Log in and capture the access token.
3. Request the balance endpoint.
4. Transfer funds to another user.
5. Retrieve transaction history.
6. Verify the health endpoint returns a healthy response.

### Suggested Test Tools

If you want to add automated tests later, consider:

- pytest
- httpx
- requests

Example command:

```bash
pytest
```

## 🚀 Deployment Guide

### Local Development

Use the built-in development server:

```bash
uvicorn app.main:app --reload
```

### Production Deployment

For production, use a process manager or ASGI server such as:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Recommended production checklist:

- Set strong `SECRET_KEY` values
- Use PostgreSQL instead of SQLite for larger deployments
- Configure trusted CORS origins instead of `*`
- Enable HTTPS
- Use environment-based configuration
- Add logging and monitoring

## ⚡ Performance Optimization Tips

- Use PostgreSQL for production workloads
- Add database indexes for frequently queried fields like usernames and emails
- Paginate transaction history when the dataset grows
- Limit the number of records returned by default
- Avoid unnecessary repeated database lookups in high-traffic routes
- Enable connection pooling in production

## 🛠️ Troubleshooting Common Issues

### 1. Module Not Found Errors

Cause: The virtual environment is not activated or dependencies are not installed.

Fix:

```bash
pip install -r requirements.txt
```

### 2. Port Already in Use

Cause: Another process is already using port 8000.

Fix:

```bash
uvicorn app.main:app --port 8001
```

### 3. Authentication Fails

Cause: Incorrect username/password or invalid token.

Fix:

- Verify the login credentials
- Ensure the `Authorization` header uses `Bearer <token>`
- Confirm the token has not expired

### 4. Transfer Fails

Cause: Insufficient balance or receiver not found.

Fix:

- Check the sender balance
- Confirm the receiver username exists and is active
- Ensure the transfer amount is greater than zero

### 5. Database Issues

Cause: Missing or corrupted local SQLite file.

Fix:

- Delete the local database file and restart the app if you are testing from scratch
- Ensure the `DATABASE_URL` is configured correctly

## 🤝 Contributing

Contributions are welcome.

### Contribution Workflow

1. Fork the repository.
2. Create a new feature branch.
3. Make your changes.
4. Add or update tests where possible.
5. Submit a pull request with a clear summary.

### Coding Guidelines

- Write clear, maintainable Python code
- Follow existing project structure
- Keep new endpoints documented
- Prefer validation and exception handling

## 📄 License

This project is currently distributed under the MIT License.

## 🗺️ Roadmap

Planned enhancements for future versions:

- Multi-currency account support
- Scheduled transfers and recurring payments
- Transaction notifications and email alerts
- Admin dashboard and user management tools
- Two-factor authentication
- Rate limiting and abuse prevention
- Webhook integrations
- Docker support and CI/CD pipelines

## 📞 Support

If you run into issues, review the troubleshooting section first. For deeper problems, inspect the FastAPI logs and verify your environment variables and database configuration.
