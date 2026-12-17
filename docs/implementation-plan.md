# Implementation plan

## Stage 0 — Foundation (current)

- Establish repository conventions, architecture and business-rule documentation.
- Add backend and frontend project scaffolds.
- Add environment examples, Docker Compose and CI.
- Validate linting, dependency installation and basic health checks.

## Stage 1 — Identity and shop onboarding

- Email OTP lifecycle, rate limits, JWT lifecycle and role permissions.
- Shop registration, admin approval, invitations and customer membership.
- Validate OTP expiry/reuse/attempt limits, unauthorized roles, duplicate invitations and shop scoping.

## Stage 2 — Catalogue and inventory

- Product/SKU catalogue, price and availability.
- Append-only stock adjustment ledger.
- Validate quantity bounds, duplicate SKU rules, auditability and concurrent stock changes.

## Stage 3 — Customer lists and order creation

- Persistent lists (maximum two active).
- Submit creates an immutable order snapshot and leaves the list intact.
- Validate that later list edits never mutate submitted orders; test repeated submissions and idempotency.

## Stage 4 — Stock exception batch

- Shopkeeper submits all shortages/substitute suggestions as one batch.
- Customer submits all decisions in one batch.
- Validate all-or-nothing decisions, duplicate/missing lines and invalid product substitutions.

## Stage 5 — Order processing and packing

- Implement explicit order state machine and packing checklist.
- Validate every legal/illegal transition, all-lines-packed requirement, duplicate actions and edit-vs-pack races.

## Stage 6 — Payment and fulfilment

- Separate payment state machine, payment submission and verification.
- Handover, customer receipt confirmation and completion.
- Validate UPI reference requirement, cash behavior, payment verification and receipt gates.

## Stage 7 — Notifications, audit and reporting

- Transactional outbox, Celery delivery, 90-day in-app notification retention, durable audit history and completed-order monthly sales.

## Stage 8 — Production hardening

- MySQL concurrency tests, security review, backups/restore drill, structured logs, metrics, health checks, deployment and Playwright end-to-end flows.

## Required quality gates

- Unit tests for domain services and state transitions.
- API tests for authentication, permissions, validation and error codes.
- MySQL integration tests for row locking and concurrency.
- Frontend component and form tests.
- Playwright tests for complete customer/shopkeeper workflows.
- CI must pass before a change is considered ready to merge.
