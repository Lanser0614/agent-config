# Money, payments and payroll

## Money and transaction integrity

Apply these checks when the operation computes, transfers, posts or corrects monetary value.

- Use exact decimal arithmetic or integer minor units with explicit currency, scale, overflow bounds and rounding rules. Choose the rounding point from the contract. Avoid binary floating point for exact monetary calculations and avoid conversion through float at I/O boundaries.
- Trace invariants for amount, currency, allowed state transitions and conservation of value where applicable. Use atomic writes, constraints and consistent concurrency control for competing debits, allocations or corrections.
- Preserve history and attributable changes according to the business rules. For sensitive financial mutations, verify auditability and authorized access using [access and audit](access-and-audit.md). Introduce double-entry only where the system owns accounting/ledger responsibilities. Preserve existing ledger rules.
- Verify boundaries, duplicate execution, concurrent writes and failure after any irreversible step. Establish compliance obligations from project requirements.

## Provider payment lifecycle

- Confirm provider-supported states and transitions for authorization, capture, refund, reversal and settlement. Scope idempotency keys to a stable business operation. Persist enough state to resume after failure, reject a conflicting payload with the same key, and enforce uniqueness under concurrent requests.
- After a timeout or disconnect, assume the provider may have accepted the payment. Query or reconcile using a stable identifier. Use retry only under a provider contract that makes the same operation safe, accounting for key expiry. Follow messaging-integrations for signature verification, replay and webhook deduplication.
- Match provider/settlement and internal records at the granularity required, including fees, partial refunds and discrepancies. Define pending and manual recovery paths. Test concurrent duplicate requests, partial success, ambiguous timeout, duplicate or late webhook, and refund bounds.

## Payroll and bonuses

- Identify effective-dated inputs, timezone and period boundaries, exact rounding and the rules in effect when a result was computed. Retain references or snapshots sufficient to reproduce historical results when later inputs can change.
- Protect a finalized period from accidental overwrite or repeat payout. Use traceable authorized corrections and preserve its recorded history. Version calculation rules when re-running old periods requires it.
- Test thresholds and rounding, late input, period rollover, repeat calculation, correction and concurrent payout creation. Accounting structures apply only to an actual accounting boundary.
