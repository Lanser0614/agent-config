# Orders, delivery and reservations

## E-commerce and delivery

Trace order, payment and fulfillment state separately and identify the authoritative record for each. Define allowed transitions and invariants for assignment, dispatch, cancellation and reassignment. Use conditional writes or constraints to prevent competing claims and duplicate dispatch. Preserve external IDs for provider status lookups and accept late/duplicate events only according to the state machine. Observe stuck or conflicting orders using existing operational tools. Test races, cancellations during dispatch, retries and state reconciliation at the corresponding boundaries.

## Booking and reservations

Protect availability with an atomic capacity or uniqueness check. Make hold expiry, timezone, cancellation and rescheduling explicit. Identify what happens when payment succeeds after the hold expires or when the provider outcome is unknown. Record the IDs needed for recovery. Test concurrent booking, expiry/confirm race, duplicate request and partial payment outcomes. Distributed compensation applies when multiple systems own irreversible steps and the business has an explicit recovery rule.
