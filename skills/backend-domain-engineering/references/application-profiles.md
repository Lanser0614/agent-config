# Application profiles

## Ordinary CRUD and REST

Use the framework path and local conventions for validation, access control, constraints and consistent errors. Preserve request/response compatibility, pagination semantics and bounds for lists. Use operational logs for diagnosis. Business audit applies where the affected operation has a real history or accountability requirement. Test success, validation, forbidden access and relevant constraint failures through the public boundary.

An ordinary list or entity edit fits native framework capabilities. Adding DDD, CQRS, event sourcing, Saga, Kafka, distributed locks, a business audit subsystem or an ORM wrapper needs evidence from the operation. For external clients, document compatibility changes and how old clients behave.

## MVP, internal tools and notifications

Use existing UI/API, storage and notification mechanisms. Use explicit defaults for settings and preserve behavior for rows created before the change. Keep authorization and integrity checks for restricted settings, including who can modify preferences for another user. Add deduplication or delivery tracking when actual repeated sends have a material effect. Test default, update and unauthorized paths as relevant.

## Legacy production changes

Trace the established contract, history and callers before editing. Preserve compatibility for old data, clients and queued payloads. Fix the root cause at the narrowest seam that covers all affected paths. Test the failing path and an existing caller or historical record that might regress. Separate wider architecture changes from the focused fix.
