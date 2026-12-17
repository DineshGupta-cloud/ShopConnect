# ShopConnect

ShopConnect connects customers with their preferred neighbourhood shop. It is not a marketplace: customers order from a shop they are connected to and pay the shopkeeper directly by UPI or cash.

## Project status

The repository contains the foundation and the initial Stage 1 authentication/shop-onboarding implementation. Stage 1 still requires a passing CI run and local MySQL/SMTP integration verification before it is considered complete.

## Stack

- Backend: Python 3.12, Django 5.2, Django REST Framework
- Database: MySQL 8.4; SQLite is used for fast automated tests
- Frontend: React, TypeScript, Vite
- Cache/rate limiting: Redis
- Background jobs: Celery (used in later stages)
- Local development: Docker Compose

## Online staging test

See [Staging deployment](docs/staging-deployment.md) for the GitHub Actions validation and the optional Railway + Vercel staging deployment. CI uses MySQL 8.4 and Redis service containers for backend tests; deployment credentials belong in GitHub Actions Secrets, never in the repository.

## Start locally

Requirements: Docker Desktop with Docker Compose.

PowerShell:

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env
docker compose up --build
```

Open the frontend at http://localhost:5173 and the API health endpoint at http://localhost:8000/api/v1/health/.

The local backend environment uses Django's console email backend. OTP emails are printed in the backend logs:

```powershell
docker compose logs -f backend
```

Create the first platform admin:

```powershell
docker compose exec backend python manage.py createsuperuser
```

For real email delivery, configure SMTP values in `backend/.env`. Do not commit that file or any production credentials.

## Stage 1 API and workflow

See [Stage 1 authentication and onboarding](docs/stage-1-authentication.md) for OTP flow, endpoints, shopkeeper registration, invitations and admin approval.

## Repository layout

```
backend/       Django project and domain apps
frontend/      React + TypeScript application
docs/          Architecture, business rules, API and operations
infra/         Deployment configuration (planned)
.github/       CI workflows
```

## Core product invariants

1. A submitted order owns an immutable snapshot of its items, quantities and submitted prices.
2. A customer's shopping list remains independent of submitted orders.
3. Stock-shortage and substitute decisions are collected as a batch; every affected line must receive a decision.
4. Payment state is independent of order state.
5. A shopkeeper cannot complete an order until payment is verified and the customer has confirmed parcel receipt.
6. The backend is authoritative for permissions, allowed actions, totals and state transitions.
7. Sensitive business actions are validated server-side and recorded for audit where appropriate.

See [Business rules](docs/business-rules.md), [Architecture](docs/architecture.md) and [Implementation plan](docs/implementation-plan.md).
