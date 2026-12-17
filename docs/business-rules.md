# ShopConnect business rules

This document separates confirmed requirements from decisions that still need the product owner's approval. An unresolved decision must not silently become a business rule in code.

## Confirmed product rules

- ShopConnect is a platform connecting customers to their preferred local shop; it does not sell goods or collect customer payments.
- Customers are invited by a shopkeeper and are linked to one shop. Customer sign-in uses email OTP.
- Shopkeepers manage their shop, invitations, catalogue, stock and orders. Admin approval is required for shop activation.
- Customer shopping lists persist after order submission. A submitted order stores its own independent snapshot; later list edits must not mutate an existing order.
- A customer can have up to two active shopping lists.
- Catalogue entries have SKU, price and availability. Inventory changes must be traceable through an append-only adjustment ledger.
- Packing requires every order line to be checked.
- Stock shortages and substitute suggestions are presented together. The customer submits decisions for all affected lines in one batch. Supported decisions: accept suggested substitute, choose another product, reduce quantity, remove line or reject suggestion. Submission is blocked until every affected line has a decision.
- Customer quantity changes/removals are allowed until the shopkeeper requests payment. Changes are audited, notify the shopkeeper, and reset the affected packing check.
- Payment is requested only after packing. Customer submits payment details; UPI requires a reference, while cash does not. Shopkeeper verification happens only after customer submission.
- Shopkeeper handover does not imply customer receipt. The customer explicitly confirms “I Have Received My Parcel”.
- Shopkeeper can complete an order only after payment is verified and customer receipt is confirmed.
- Customer cancellation is allowed while an order is Pending.
- Payment status and order status are separate state machines.
- Backend authorization and allowed-actions data are authoritative. Invalid and duplicate transitions are rejected.
- In-app notifications are retained for 90 days. Audit history is not the same as notification history.
- Monthly sales are calculated from completed orders.

## Confirmed order statuses

Pending, Accepted, Processing, On hold, Packed, Ready for pickup, Out for delivery, Parcel received, Completed, Cancelled.

The exact legal transition graph, including how an order resumes from On hold, must be specified in the domain service and tested.

## Confirmed payment statuses

NOT_REQUESTED, REQUESTED, SUBMITTED, VERIFIED, REJECTED.

Payment transitions must never be inferred from order status.

## Decisions requiring owner confirmation

The following are intentionally not finalized:

1. Customer edits after acceptance: stop edits when processing starts, or allow edits until payment request (the latter was previously described as the current behavior).
2. Cancellation after acceptance: disallow completely, or allow a cancellation request for shopkeeper approval.
3. Inventory reservation point: order acceptance, order submission, or start of processing.
4. Payment verification timing relative to handover: before handover, or after handover but before completion.
5. Partial payments: full payment only, or support partial payments and balances.
6. Price changes after order submission: always retain submitted price, request customer approval for changed price, or define a specific exception.
7. Delivery failure/undelivered parcel handling and retry/cancellation path.
8. Refund recording and approval when a verified payment must be returned.
9. Whether customer-to-shop reassignment is supported, and what happens to old orders.
10. Whether payment request supports multiple methods or one selected method per order.

Until approved, implementation must avoid hard-coding assumptions for these cases or clearly isolate provisional policy behind a service/configuration boundary.
