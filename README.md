# ShopConnect

ShopConnect connects customers with their preferred neighbourhood shop. It is not a marketplace: customers order from a shop they are connected to and pay the shopkeeper directly by UPI or cash.

## Project status

This repository is being built from scratch. The first delivery establishes the project structure, architecture and development workflow. Business workflows will be implemented only against the confirmed rules documented in `docs/business-rules.md`.

## Planned stack

- Backend: Python, Django, Django REST Framework
- Database: MySQL 8.4 in production; SQLite for fast unit tests where suitable
- Frontend: React, TypeScript, Vite
- Background work: Celery + Redis
- Local development and deployment: Docker Compose
- Quality: Django tests, API tests, frontend tests and Playwright end-to-end tests

## Core product areas

- Customer authentication using email OTP
- Shop registration, approval and customer invitations
- Shop catalogue, pricing and inventory
- Persistent customer shopping lists
- Immutable order item snapshots
- Batched stock-shortage and substitute decisions
- Order processing, packing checklist and handover
- Separate payment and order state machines
- Customer parcel-received confirmation
- Shopkeeper completion and monthly sales
- Role-based administration, audit log and notifications

## Repository layout

```
backend/       Django project and domain apps
frontend/      React + TypeScript application
docs/          Architecture, business rules, API and operations
infra/         Docker and deployment configuration
.github/       CI workflows and contribution templates
```

## Development

The exact setup commands and environment variables will be added with the backend and frontend scaffolding. Never commit real secrets. Copy example environment files and supply local values.

## Important invariants

1. A submitted order owns an immutable snapshot of its items, quantities and submitted prices.
2. A customer's shopping list remains independent of submitted orders.
3. Stock-shortage and substitute decisions are collected as a batch; every affected line must receive a decision.
4. Payment state is independent of order state.
5. A shopkeeper cannot complete an order until payment is verified and the customer has confirmed parcel receipt.
6. The backend is authoritative for permissions, allowed actions, totals and state transitions.
7. Every sensitive business action is validated server-side and recorded for audit where appropriate.

See [Business rules](docs/business-rules.md), [Architecture](docs/architecture.md) and [Implementation plan](docs/implementation-plan.md).
