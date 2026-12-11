---
name: jvm-spring-engineering
description: Use when implementing or reviewing Java, Kotlin or Spring Boot ("добавь Spring MVC endpoint", "проверь @Transactional", "исправь Kotlin coroutine cancellation").
---

# JVM and Spring engineering

Check the Gradle/Maven wrapper, toolchain and release target, Spring BOM and compiler plugins, plus the runtime image. Use the module's versions and conventions. Pick the sections that apply.

- **Java.** Model nullability and failure explicitly. Check collection ordering, mutability, equality and generics at boundaries. Use records and newer language features when supported and appropriate. Prefer immutable values and typed exceptions with preserved causes.
- **Kotlin.** Model nullability at Java interop boundaries. Avoid unchecked platform types and forced unwraps. Check whether data-class equality and shallow `copy` fit the domain. Preserve coroutine scope, cancellation and dispatcher behavior in coroutine code.
- **Concurrency.** Identify the lifecycle of mutable state, thread pool and cancellation from existing configuration. Verify isolation of per-request state in singleton beans and cancellation/cleanup in coroutine work.
- **Spring HTTP.** Identify MVC or reactive stack from module dependencies and neighboring controllers. Extend that stack. Check Bean Validation, exception mapping and security at the public boundary.
- **Spring transactions.** Trace invocation through the injected bean and proxy, check propagation and rollback policy, and test failure between related writes. A write asserted through an autowired service can reveal self-invocation that bypasses transaction advice. Calling a private annotated method from the same bean can leave changes committed outside the intended boundary.

See [Spring application boundaries](references/spring.md) for JPA fetch plans, configuration, migrations and test slices.
