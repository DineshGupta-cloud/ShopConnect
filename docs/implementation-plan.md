# Implementation plan

This plan follows the approved rules in [business-rules.md](business-rules.md). The backend owns permissions, order/payment transitions, totals, stock reservation and allowed actions.

## Stage 0 — Foundation

- [x] Repository conventions, architecture and approved business-rule documentation.
- [x] Django REST API and React + TypeScript + Vite scaffolds.
- [x] Environment examples, Docker Compose and CI workflow.
- [ ] Verify the foundation build and CI in a live runner.

## Stage 1 — Identity and shop onboarding

**Implementation status:** Initial backend and frontend flows are committed. GitHub Actions passed on the Stage 1 pull request (9 backend tests; frontend typecheck, lint and production build all passed). Stage 1 remains in progress until local MySQL/SMTP integration checks and production session/security review are completed.

- [x] Email OTP challenge: six-digit cryptographic code, hashed storage, five-minute expiry, one-time use and five-attempt limit.
- [x] Resend cooldown and email/IP request throttling through Redis cache.
- [x] Generic OTP request response to reduce account enumeration.
- [x] Shopkeeper email verification and one-time, short-lived registration grant.
- [x] Customer invitation-only onboarding and one-shop-per-customer database relationship.
- [x] Server-side CUSTOMER, SHOPKEEPER and ADMIN permission checks.
- [x] Shop registration with PENDING status.
- [x] Admin pending-shop queue and approve/reject actions; rejection requires a reason.
- [x] Customer, shopkeeper and admin initial React screens.
- [x] Initial automated tests for OTP, customer invitation, shop registration, role denial and shop approval.
- [x] Run GitHub Actions CI: Django checks and 9 backend tests passed; frontend typecheck, lint and production build passed.
- [ ] Verify migrations and API flows against MySQL 8.4.
- [ ] Verify SMTP delivery, rate limits across multiple backend workers, and JWT refresh/rotation.
- [ ] Add production-grade session handling, audit events for onboarding and admin review, and full security review before public release.

Stage 1 API details: [stage-1-authentication.md](stage-1-authentication.md).

## Stage 2 — Catalogue and inventory

- Product/SKU catalogue, price and availability.
- Append-only inventory adjustment ledger.
- Stock accounting for on-hand, reserved and available quantities.
- Reservation occurs when the shopkeeper starts Processing; reserve atomically and re-check stock under MySQL row locks.
- Validate quantity bounds, duplicate SKU rules, negative-stock prevention, reservation idempotency, concurrent processing attempts and reservation release/consumption ledger entries.

## Stage 3 — Customer lists and order creation

- Persistent customer lists with a maximum of two active lists.
- Submit creates an immutable order snapshot containing item, quantity, unit price and submitted details; the customer list remains intact.
- Maintain an order working version and append-only amendment history separately from the original snapshot.
- Validate later list edits never mutate submitted orders; test repeated submissions, idempotency and price/quantity snapshot correctness.

## Stage 4 — Stock exception batch

- Shopkeeper submits all shortage/substitute suggestions for an order in one batch.
- Customer submits all decisions in one batch: accept substitute, choose another product, reduce, remove or reject.
- Apply the batch atomically only when every affected line has one valid decision.
- Validate missing/duplicate decisions, invalid product substitutions, quantities, price changes and stale order versions.

## Stage 5 — Order edits, approval and packing

- Pending order edits can be applied after validation.
- After acceptance, customer edits become amendment requests and require explicit shopkeeper approval. Requests are allowed until the first payment is submitted.
- Approved amendments update the working order, preserve the immutable original snapshot and append audit history.
- If an amendment affects packed/checklisted lines, reset those checks; revalidate all affected lines before Packed.
- Implement explicit order state machine, On hold reason/resume path and mandatory all-lines packing checklist.
- Validate every legal/illegal transition, edit approval/rejection, edit-vs-pack race, price approval, price lock after packing starts, incomplete packing and duplicate actions.

## Stage 6 — Payment and fulfilment

- Separate order state and payment ledger/state.
- Payment request is allowed only after Packed.
- Support multiple partial payment entries. Each entry is customer-submitted and then independently verified or rejected by the shopkeeper.
- Require UPI reference for UPI submissions; cash needs no reference.
- Calculate payable total, verified-paid total and outstanding amount on the backend.
- Handover is blocked until verified-paid total covers the payable order total. Completion is blocked until handover and customer parcel-received confirmation are recorded and the balance is fully settled.
- Validate duplicate payment submissions, invalid amounts, UPI reference, cash behavior, verification authorization, rejected payments, partial-payment accumulation, overpayment prevention, handover-before-full-payment and completion-before-receipt.

## Stage 7 — Notifications, audit and reporting

- Transactional outbox and Celery delivery.
- 90-day in-app notification retention; durable append-only audit history.
- Notify customers and shopkeepers about invitations, order updates, amendment requests/decisions, stock exception batches, payment submissions/results, handover and receipt.
- Monthly sales reports use completed orders and server-authoritative amounts.
- Validate outbox retry/deduplication and ensure notifications never send before transaction commit.

## Stage 8 — Production hardening

- MySQL/InnoDB concurrency tests for stock reservation, amendment approval, packing, payment verification, handover and completion.
- Security review: OTP abuse, authorization, shop scoping, object-level access, secrets, CORS/CSRF and rate limiting.
- Backups and restore drill, structured logs, metrics, health checks, deployment and Playwright end-to-end flows.
- Explicitly design delivery failure, refunds, accepted-order administrative cancellation, customer shop reassignment and overpayment before releasing those features.

## Required quality gates

- Unit tests for domain services, money calculations and state transitions.
- API tests for authentication, permissions, validation and stable business error codes.
- MySQL integration tests for row locking and concurrency; SQLite is not a substitute for these.
- Frontend component and form tests, including pending/approved/rejected amendment states and partial-payment balances.
- Playwright tests for complete customer/shopkeeper journeys.
- CI must pass before a change is considered ready to merge or deploy.
