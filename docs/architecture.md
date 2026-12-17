# Architecture

## System shape

A modular Django REST API is the source of truth. The React single-page application is a client of that API. MySQL stores durable business data; Redis is used for Celery broker/cache responsibilities. Celery handles asynchronous email and notification delivery.

```
Browser (React + TypeScript)
          |
       HTTPS / JSON
          |
     Django REST API
      |     |      |
   MySQL  Redis  Outbox
                  |
               Celery
                  |
          Email / notifications
```

## Backend boundaries

- identity: OTP challenge, verification, access/refresh token lifecycle
- shops: registration, approval, shop profile, customer invitations and membership
- catalogue: products/SKUs, prices, availability and stock ledger
- shopping: persistent customer lists and list items
- orders: immutable order snapshots, state transitions, packing, handover and receipt
- payments: payment request, customer submission, shopkeeper verification and immutable submission history
- notifications: in-app notification records and delivery outbox
- audit: append-only business action history
- reporting: completed-order sales summaries

Apps should communicate through explicit service functions for cross-domain business operations rather than importing each other's models into view logic.

## Transaction and concurrency rules

- Use Django `transaction.atomic()` around multi-row business operations.
- On MySQL/InnoDB, lock rows with `select_for_update()` where concurrent actions could oversell stock, double-process an order, or race an edit against packing.
- Re-check permissions, current status, version and stock after acquiring locks.
- Add database uniqueness/check constraints for invariants that can be represented at the database layer.
- Use idempotency keys for retryable customer/shopkeeper commands.
- Write notification outbox records in the same transaction as the business change. Deliver asynchronously after commit; never send email while holding database locks.
- SQLite is useful for fast tests but does not prove MySQL row-lock behavior. Run dedicated MySQL integration/concurrency tests before production.

## Security

- Enforce role and shop-membership permissions in backend permission/service layers, not only in the UI.
- Hash OTPs; expire challenges; limit attempts and resend frequency; never log OTP values.
- Keep secrets in environment variables or a secret manager.
- Validate ownership and shop scope on every object lookup.
- Use HTTPS, secure cookie/token handling appropriate to the chosen auth design, CORS allowlists, CSRF protection where cookie authentication is used, and rate limits on OTP endpoints.
- Audit sensitive actions without storing credentials or unnecessary payment secrets.

## API conventions

- Version routes under `/api/v1/`.
- Return consistent validation and business error shapes with stable error codes.
- Include backend-computed `allowed_actions` and current version in order responses.
- The frontend renders actions offered by the backend; it must not be the authority for transitions.
