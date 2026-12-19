# ShopConnect

ShopConnect connects customers with their preferred neighbourhood shop. It is not a marketplace: customers order from a shop they are connected to and pay the shopkeeper directly by UPI or cash.

## Current implementation status

The repository contains the foundation and Stage 1 authentication/shop onboarding, plus the staged shopping/order workflow implementation. Do not treat every planned feature as production-ready until its tests and end-to-end flows pass. See [Implementation plan](docs/implementation-plan.md).

## Stack

- Backend: Python 3.12, Django 5.2, Django REST Framework
- Database: MySQL 8.4 in local Docker and production; SQLite is available for fast tests
- Frontend: React, TypeScript, Vite
- Cache/queue: Redis
- Local development: Docker Compose

## Run locally on Windows 10/11

### Prerequisites

Install Docker Desktop and make sure it is running. Install Git. You do not need to install Python, Node.js or MySQL on Windows when using the Docker Compose workflow.

### 1. Clone the repository

```powershell
git clone https://github.com/DineshGupta-cloud/ShopConnect.git
cd ShopConnect
```

To test the current development branch instead of main:

```powershell
git fetch origin
git checkout feature/local-development-build
```

### 2. Create local environment files

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env
```

The example backend file is configured for local development and console email. Never commit `.env` files or production credentials.

### 3. Start services

```powershell
docker compose up --build
```

The first build may take several minutes. Keep this terminal open.

### 4. Open the application

- Frontend: http://localhost:5173
- API health: http://localhost:8000/api/v1/health/
- Django admin: http://localhost:8000/admin/

### 5. Read OTP in local logs

Local development uses Django's console email backend. When an OTP is requested, read the backend terminal output or run:

```powershell
docker compose logs -f backend
```

Use the printed code in the frontend. This is only for local testing; configure verified SMTP before testing email delivery online.

### 6. Create the first administrator

In a second PowerShell window, from the repository folder:

```powershell
docker compose exec backend python manage.py createsuperuser
```

The first platform admin must be created explicitly. Never add a public admin-creation endpoint.

### 7. Run checks

```powershell
docker compose exec backend python manage.py check
docker compose exec backend python manage.py test
docker compose exec frontend npm run typecheck
docker compose exec frontend npm run lint
docker compose exec frontend npm run build
```

### Stop and reset local services

Stop containers but keep database data:

```powershell
docker compose down
```

Delete local database data and start fresh (destructive):

```powershell
docker compose down -v
```

## Local development without Docker

Backend:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

The default settings use SQLite if `DB_ENGINE` is not set. Redis-backed cache features require a local Redis instance or Docker Compose.

Frontend (new terminal):

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

## Local API and email configuration

- API prefix: `/api/v1/`
- Frontend API URL: `VITE_API_BASE_URL=http://localhost:8000/api/v1`
- Local email: console backend; OTP appears in backend logs.
- MySQL/Redis are provided by Docker Compose.
- Never paste Railway, SMTP, database or JWT secrets into source code.

## Deployment

See [Staging deployment](docs/staging-deployment.md). Do not deploy until local migrations, checks, and browser smoke tests pass.

## Core product invariants

1. Submitted orders own a snapshot of their items, quantities and prices; the persistent customer shopping list remains independent.
2. Stock is reserved when the shopkeeper starts processing, not when the customer submits an order.
3. Shortages and substitutions are handled in a batch.
4. Payment is directly between customer and shopkeeper; ShopConnect never holds customer funds.
5. Payment must be fully verified before handover.
6. The customer confirms parcel receipt before the shopkeeper can complete the order.
7. Permissions, totals and state transitions are enforced by the backend.

See [Business rules](docs/business-rules.md), [Architecture](docs/architecture.md) and [Implementation plan](docs/implementation-plan.md).
