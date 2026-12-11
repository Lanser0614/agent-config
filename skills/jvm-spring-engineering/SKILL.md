---
name: jvm-spring-engineering
description: Implement or review Java, Kotlin and Spring Boot code with the project's JVM toolchain, Spring stack, persistence and test conventions.
---

# JVM and Spring engineering

Check the Gradle/Maven wrapper, toolchain and release target, Spring BOM and compiler plugins, plus the runtime image. Use the module's versions and conventions. Pick the sections that apply.

- **Java.** Model nullability and failure explicitly. Check collection ordering, mutability, equality and generics at boundaries. Use records and newer language features when supported and appropriate. Prefer immutable values and typed exceptions with preserved causes.
- **Kotlin.** Model nullability at Java interop boundaries. Avoid unchecked platform types and forced unwraps. Check whether data-class equality and shallow `copy` fit the domain. Preserve coroutine scope, cancellation and dispatcher behavior in coroutine code.
- **Concurrency.** Check who owns shared state, executor bounds and context propagation. Keep mutable request data out of singleton objects. Consider blocking I/O, pooled resources, thread safety and shutdown before adopting a new concurrency mechanism.
- **Spring Boot.** Read [Spring application boundaries](references/spring.md) for HTTP, persistence, configuration and test changes. Preserve MVC or reactive architecture as established by the application. Use Spring Cloud only for a concrete requirement in that deployment.
