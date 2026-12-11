---
name: php-laravel-engineering
description: Implement or review PHP and Laravel code using the project's PHP version, Laravel conventions, Eloquent, request boundaries and test tools.
---

# PHP and Laravel engineering

Inspect Composer constraints and lockfile, platform overrides, runtime/CI images and nearby code. Use syntax and APIs supported by the deployed versions. For standalone PHP, use the existing PSR conventions, type contracts and autoloading. Validate input before relying on types; use enums, readonly objects and generics via PHPDoc where they make real constraints explicit.

For Laravel changes read the applicable sections of [Laravel application boundaries](references/laravel.md). Prefer existing framework idioms, domain code and tests. Introduce a service, interface, repository or DTO only when it owns behavior, protects a boundary or matches an established project convention.
