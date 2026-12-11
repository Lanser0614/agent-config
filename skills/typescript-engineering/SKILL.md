---
name: typescript-engineering
description: Implement or review TypeScript code where typed API boundaries, generated clients, compiler settings, or runtime data validation matter.
---

# TypeScript engineering

- Confirm TypeScript/Node versions, package manager, workspace scripts and tsconfig inheritance. Preserve existing target, module resolution, strictness and generated-code conventions.
- Treat decoded API data as untrusted at runtime. Validate with the existing decoder or schema, then use the resulting type. Use discriminated unions where variants have different behavior and narrow before using them. Avoid coercion through assertions when a missing field or unknown variant can occur.
- Keep generated clients in sync with their source schema using the project's generator. Preserve optional/nullable semantics, wire format and error mapping. Check request cancellation and stale async updates where they affect callers.
- Use configured type checks and focused tests. Cover failed decoding, legacy payloads or contract changes when relevant.
