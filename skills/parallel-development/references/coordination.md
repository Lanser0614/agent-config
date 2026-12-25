# Dependencies, task contracts and test isolation

## Compare designs before splitting implementation

When several participants are already authorized to assess a consequential design, share the same goal, constraints and relevant sources. Keep this phase read-only. Use separate initial assessments where available. In a shared thread, disclose proposals already seen and check a different assumption. Never invent independent opinions.

1. Trace one concrete example through the current code. Identify the existing source of truth, its owner and the smallest change that could work.
2. Exchange the strongest counterexample to each proposal, including your own. Check whether a simpler option loses a required guarantee or a more complex one protects an unconfirmed assumption. Cite a source or label the uncertainty.
3. Compare behavior, compatibility, rollout and maintenance on the same example. Record the deciding fact, accepted risk and condition for revisiting the choice. If one business decision changes the outcome, ask that question. Otherwise continue within the original scope.

Participants may agree. No extra agent, approval, implementation or Git operation is implied by a design discussion.

## Decompose before launching

| Task relationship | Handling |
|---|---|
| Independent file ownership, interfaces and infrastructure | Run concurrently in distinct authorized workspaces. |
| One task needs the output of another | Establish the prerequisite first, then give the consumer the verified base or contract. |
| Overlapping files, public APIs, shared domain invariants or migrations | Agree the contract and ordering before delegation. Keep edits with one owner or work sequentially across the conflict. |

The coordinator handles decomposition, authorizations, status and final review, and reuses completed worker investigation. A feature worker owns one task and its tests within the assigned checkout. A reviewer stays read-only and reports concrete findings and locations. An optional verifier runs allowed checks in an isolated environment; writing tests requires separate file ownership or coordination with the implementation worker.

## Send a concise task contract

Include objective and expected behavior, business invariants, scope and file/module ownership, project restrictions, worktree path and base commit, dependencies, acceptance criteria, allowed verification commands and forbidden operations. Require the worker to inspect local project instructions and neighboring code, load the relevant engineering skills, and report changed paths, actual check results, risks and blockers.

Keep a session-local table with task ID and description, dependency, owner, path, base, branch, status and verification. Avoid sending the entire conversation. A worker that needs an out-of-scope file or contract reports the dependency to the coordinator. Workers may not spawn further workers, edit another checkout, integrate changes, publish or clean up.

Choose verification and engineering skills by the operation's stack, domain and risk. Parallel execution does not justify new layers or weaker checks. Ordinary CRUD follows local conventions. A financial operation can require precise values, duplicate prevention, concurrency checks and auditability.

## Verify infrastructure separately from Git

Confirm that concurrent test runs own distinct resources or use isolated in-process fixtures. Inspect configuration and endpoints without reading secret values.

| Stack | Check before running concurrently |
|---|---|
| Laravel / PHP | Test profile and DB/schema, SQLite file paths, Redis databases and prefixes, cache and storage, Horizon/queue namespaces, app ports. |
| Java / Spring Boot | Test profiles and schemas, H2 names or Testcontainers scope, output directories, Redis namespaces, broker consumer groups, HTTP ports. |
| Docker Compose | Project name, named containers, volumes, networks and host port mappings. Distinct Compose names still share a host port if it is fixed. |
| Kafka | Test broker, topics, consumer groups and offsets. Reuse of a group or topic can interfere with replays and assertions. |

With a confirmed safe test environment but shared mutable resources, serialize the affected checks or use verified independent fixtures. If isolation or authorization is unclear, leave the affected checks unrun and report the blocker. Keep production and staging services out of testing. Keep shared development configuration and credentials untouched.
