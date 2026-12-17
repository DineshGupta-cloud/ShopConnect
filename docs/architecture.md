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
- orders: immutable submitted snapshots, mutable working version, amendment requests/approvals, state transitions, packing, handover and receipt
- payments: append-only partial payment entries, customer submissions, shopkeeper verification and outstanding balance
- notifications: in-app notification records and delivery outbox
- audit: append-only business action history
- reporting: completed-order sales summaries

Apps should communicate through explicit service functions for cross-domain business operations rather than importing each other's models into view logic.

## Order and amendment model

- Preserve the submitted order snapshot permanently.
- Keep the current approved working order/version separate from that snapshot.
- A customer edit after acceptance creates an amendment request; it does not immediately mutate the order.
- Shopkeeper approval applies the amendment in a transaction, records before/after values and increments the order version.
- Customer amendments are permitted until the first payment is submitted.
- An amendment affecting a packed line resets its packing check. The order cannot remain Packed if the amendment invalidates packing.
- Price changes proposed before packing require customer approval. Once packing starts, the current approved order prices are locked.
- Every action checks the current order version to prevent stale or racing updates.

## Inventory reservation

- Do not reserve stock on order submission or acceptance.
- Reserve stock when the shopkeeper starts Processing.
- Re-check available quantity while holding the relevant MySQL/InnoDB row locks.
- Reservation and its ledger event must commit atomically with the order transition.
- Prevent duplicate reservations through idempotency and order-scoped uniqueness constraints.

## Payment ledger

- Keep order status independent from payment status.
- Store each partial payment as its own append-only entry with amount, method, customer submission details, submission time, verification outcome and verifier.
- UPI requires a reference; cash does not.
- Only verified payment entries contribute to the verified-paid total.
- Handover is allowed only when verified-paid total covers the payable order total.
- Completion requires customer receipt confirmation and full settlement.
- Calculate payable total, verified-paid total and outstanding amount on the server using decimal arithmetic; never trust client-calculated totals.

## Transaction and concurrency rules

- Use Django `transaction.atomic()` around multi-row business operations.
- On MySQL/InnoDB, lock rows with `select_for_update()` where concurrent actions could oversell stock, double-process an order, or race an edit against packing/payment.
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
- Include backend-computed `allowed_actions`, payment summary and current order version in order responses.
- The frontend renders actions offered by the backend; it must not be the authority for transitions.
