# PaySplit API Testing Guide

## API Documentation

When the application is running, visit:

- Swagger UI: <http://127.0.0.1:8000/docs\>
- ReDoc: <http://127.0.0.1:8000/redoc\>
- OpenAPI specification: <http://127.0.0.1:8000/openapi.json\>

## Health Check

```bash
curl http://127.0.0.1:8000/health
```

## Authentication

### Register

```bash
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "John Doe",
    "email": "john@example.com",
    "password": "YOUR_PASSWORD"
  }'
```

### Login

```bash
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"john@example.com","password":"YOUR_PASSWORD"}'
```

Use the access token returned by authentication for protected endpoints. In the
examples below, replace `YOUR_ACCESS_TOKEN` with your actual token.

## User Profile

```bash
curl http://127.0.0.1:8000/users/me \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## Wallets

### List wallets

```bash
curl http://127.0.0.1:8000/wallets \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

### Create wallet

```bash
curl -X POST http://127.0.0.1:8000/wallets \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{}'
```

## Beneficiaries

### List beneficiaries

```bash
curl http://127.0.0.1:8000/beneficiaries \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## Split Rules

### List split rules

```bash
curl http://127.0.0.1:8000/split-rules \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## Split Executions

### Preview available allocations

```bash
curl http://127.0.0.1:8000/split-executions/preview \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

### List executions

```bash
curl http://127.0.0.1:8000/split-executions \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## Banks

### List supported Nigerian banks

```bash
curl http://127.0.0.1:8000/banks/NG \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

## KYC

KYC endpoints require the request bodies defined in the API documentation and
valid provider sandbox credentials.

- `POST /kyc/bvn`
- `POST /kyc/liveness`

## Salary Accounts

### Get salary account

```bash
curl http://127.0.0.1:8000/salary-accounts \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

Creating a salary account requires completed KYC and configured Monnify
credentials.

## Transfers

Transfer validation and disbursement require configured Monnify credentials and
valid beneficiary information.

- `POST /transfers/validate-account`
- `POST /transfers/{transfer_id}/initiate`
- `POST /transfers/{transfer_id}/authorize`
- `GET /transfers/{transfer_id}/status`

## Webhooks

Monnify sends payment and disbursement events to:

`POST /webhooks/monnify`

Use the provider sandbox webhook configuration to test incoming events. Do not
send fabricated production payment confirmations.

## Important

Request bodies and required fields can be inspected in Swagger UI. These examples
are starting points; use the exact schemas displayed by the running application.
