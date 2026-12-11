---
name: service-runtime-engineering
description: Diagnose measured service performance or observability, or change existing Docker, Kubernetes and runtime deployment configuration.
---

# Service runtime engineering

Confirm the environment and version from deployment manifests, container build and monitoring configuration.

- **Performance.** Reproduce the relevant latency, throughput or resource bottleneck in an isolated environment. Use query plans, profiling and saturation metrics to decide whether batching, indexing, cache, pooling or code changes address it. Check resource limits, backpressure and p95/p99, including errors, with a comparable workload.
- **Observability.** Use the established log, metric and tracing stack. Tie health and metrics to observable failure modes and pick bounded metric labels. Propagate correlation across boundaries where helpful; protect sensitive context. Verify the signal a responder will use.
- **Docker.** Use the existing base image and reproducible dependency inputs, check architecture and runtime user, keep secrets out of build layers, and preserve startup/shutdown semantics. Use Compose services in approved local isolation.
- **Kubernetes.** Respect existing chart/manifests and rollout policy. Distinguish readiness, liveness and startup probes, align resource requests/limits and termination grace, and validate changes by rendering or in an approved isolated environment. Check rollout and recovery with old/new versions in play.
