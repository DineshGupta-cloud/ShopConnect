# ShopConnect business rules

This document records the approved ShopConnect product rules. These rules are the source of truth for implementation and tests.

## 1. Product and account model

- ShopConnect connects customers to their preferred local shop. It is not a marketplace, does not sell products, and does not collect or hold customer payments.
- Customers are invited by a shopkeeper, sign in using email OTP, and are linked to one shop.
- Shopkeepers manage one shop, invitations, catalogue, stock and orders.
- Shop registration requires admin approval before the shop becomes active.
- Backend role, ownership and shop-membership checks are authoritative.

## 2. Customer shopping lists and order snapshots

- A customer can have up to two active shopping lists.
- Shopping lists persist after order submission; submission does not clear or lock the customer's ongoing list.
- Every submitted order stores an independent snapshot of products, quantities, unit prices and relevant submitted details.
- Later edits to a shopping list must never change an existing order snapshot.
- Order amendments are stored separately with actor, timestamp, old values, new values, reason/status and approval history. The original submitted snapshot remains immutable.

## 3. Catalogue and inventory

- Catalogue entries have a SKU, price and availability.
- Inventory changes are recorded in an append-only stock adjustment ledger.
- **Stock is reserved when the shopkeeper starts processing the order**, not when the customer submits it or when the shopkeeper merely accepts it.
- Reservation must be atomic and must re-check available stock under a database lock. If the required quantity is no longer available, the shopkeeper must resolve the shortage through the batch stock-exception workflow before processing can continue.
- Reserved quantities must not be allocated to another order. Reservation release/consumption must be recorded in the inventory ledger and tied to the relevant order.

## 4. Stock shortages and substitute decisions

- The shopkeeper submits all stock-shortage and substitute suggestions for an order together as one batch.
- The customer receives and responds to all affected lines together in one batch.
- Supported customer decisions: accept the suggested substitute, choose another product, reduce quantity, remove the line, or reject the suggestion.
- Every affected line must have exactly one valid decision before the batch can be submitted.
- Validate replacement product eligibility, quantity and price before accepting the batch. Notify the shopkeeper of the complete result.
- Do not partially apply a malformed or incomplete decision batch.

## 5. Order edits and approval

- Customers may request quantity changes or line removals **at any time before the first payment is made/submitted for the order**.
- Once an order is Accepted, every customer-requested change requires explicit shopkeeper approval before it changes the active order.
- Pending-order changes may be applied without shopkeeper approval, subject to normal validation.
- A requested change is not effective until approved. The customer must see whether each amendment is pending, approved or rejected.
- Approved amendments update the order's current working version and totals, but never overwrite the original submitted snapshot or amendment history.
- If an approved amendment affects an item already checked during packing, reset that item's packing check. If the amendment changes quantities or lines after packing has started, the shopkeeper must re-check the affected lines before the order can be Packed or handed over.
- Use order version checks/locking so a concurrent approval cannot race with packing or payment submission.
- After the first payment submission, customer order edits are disabled. Any correction thereafter must be handled through an explicit shopkeeper/admin adjustment or refund workflow, not by mutating the order.

## 6. Order cancellation

- Customers may cancel an order only while its status is Pending.
- Once the shopkeeper accepts the order, customer self-service cancellation is not available.
- Cancellation is a terminal order state. All permitted stock reservations must be released if a future administrative/shopkeeper cancellation path is introduced.

## 7. Order lifecycle and packing

Approved order statuses:
- Pending
- Accepted
- Processing
- On hold
- Packed
- Ready for pickup
- Out for delivery
- Parcel received
- Completed
- Cancelled

Rules:
- The shopkeeper accepts an order before processing.
- Stock reservation occurs atomically when the shopkeeper starts Processing.
- On hold requires a reason and must have an explicit, tested resume path.
- Every order line must be checked in the packing checklist before the order can become Packed.
- Shopkeeper handover is recorded separately and does not mean the customer has received the parcel.
- The customer must explicitly confirm “I Have Received My Parcel”; this moves the order to Parcel received.
- The shopkeeper may mark the order Completed only after the customer has confirmed receipt and all payable amounts have been verified as paid.
- Customer cancellation is allowed only from Pending.

## 8. Product price changes after order submission

- The submitted order snapshot always preserves the unit prices and totals originally submitted by the customer.
- **Before packing starts:** if the shopkeeper proposes a price change for an order item, the changed price must be shown to the customer and explicitly approved by the customer before it affects the active order total. Rejection leaves the existing order price unchanged; the shopkeeper may remove the item or use the approved stock-exception/edit process.
- **After packing starts:** prices for that order are locked to the currently approved order prices. The shopkeeper cannot change an item's price for that order after packing has started.
- An approved pre-packing price change is an auditable amendment; it does not rewrite the original submitted snapshot.
- A price amendment must be version-checked and must not race with packing or payment submission.

## 9. Payment and fulfilment

- Payment is separate from order status. Never infer payment state from order state.
- The shopkeeper may request payment only after the order is Packed.
- Customers may make partial payments. Each payment is a separate payment entry with amount, method, submitted details, timestamps and verification outcome; payment history is append-only.
- Customer submits each payment entry. UPI submissions require a UPI reference; cash submissions do not require a reference.
- Shopkeeper verification is permitted only after the customer has submitted that payment entry.
- **Every payment entry must be verified before it contributes to the verified-paid total. Handover is permitted only when the sum of verified payments covers the current payable order total.** Multiple partial payments may be submitted and verified to reach that total.
- A rejected payment does not reduce the outstanding balance. The customer may submit a corrected/new payment entry.
- The customer must confirm parcel receipt after handover.
- Completion requires both customer receipt confirmation and full settlement of the payable total through verified payment entries.
- Do not store card credentials, UPI PINs or other payment secrets. ShopConnect records payment claims/references; it does not initiate or hold the money transfer.

Suggested payment summary fields: payable_total, verified_paid_total, outstanding_amount. Compute them server-side using decimal money values. Ensure verified_paid_total cannot exceed payable_total unless an explicitly approved overpayment/refund policy is later added.

## 10. Audit, notifications and reporting

- Sensitive business actions and all order/payment amendments are auditable.
- Audit history is durable and append-only; it is separate from in-app notification retention.
- In-app notifications are retained for 90 days.
- Use a transactional outbox: commit the business action and notification event together, then deliver asynchronously.
- Monthly sales reports are based on completed orders and must use server-side authoritative totals.

## 11. Backend enforcement and concurrency

- The backend is the source of truth for current state, totals, permissions and allowed actions.
- Include current order version and backend-computed allowed_actions in order responses.
- Reject invalid transitions, unauthorized shop/customer access, incomplete batch decisions, duplicate actions and stale-version writes with stable error codes.
- Use database transactions and row locks for stock reservation, order amendment approval, packing, payment submission/verification, handover and completion.
- Idempotency keys are required for retryable commands that could otherwise create duplicate reservations, payments or state transitions.
- Test MySQL/InnoDB locking and concurrency; SQLite tests alone are insufficient.

## 12. Remaining operational policies

These are not among the six decisions just approved and must be designed before the corresponding feature is released:
- Delivery failure, undelivered parcel and retry handling.
- Refund/return authorization and how verified payments are reversed.
- Customer reassignment to another shop and access to historical orders.
- Whether an admin/shopkeeper can cancel an accepted order and the required reason/notification flow.
- Overpayment handling and whether a verified payment above the payable total is ever permitted.

Do not silently invent these policies in code. Keep them out of scope or isolate them behind explicit policy decisions until approved.
