---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

TDD is the red → green loop. This skill is the reference that makes that loop produce tests worth keeping: what a good test is, where tests go, the anti-patterns, and the rules of the loop. Every section applies on every cycle: consult them before and during the loop, not after.

The loop produces two outputs with different quality bars and lifecycles: **scenario evidence** for the current change and review, and **durable tests** that protect project health. Tests are born ephemeral and earn permanence at graduation — see the gate below before writing any test.

Read the repository's coding standards (e.g. `CODING_STANDARDS.md`) before implementing — its testing section owns test-layer placement, its UI section owns any UI change — and the development docs (e.g. `DEVELOPMENT.md`) for command selection before adding probes or changing test placement.

When exploring the codebase, read the project's domain glossary (if it exists) so test names and interface vocabulary match the project's domain language, and respect the ADRs in the area you're touching.

## Ephemeral probes and the graduation gate

Development tests start as **scratch probes**: ephemeral, worktree-local, referenced by no permanent recipe, and never committed or admitted to permanent gates. Call the Skill tool with "scratch" for the probe lifecycle: placement, disposable runner, handoff, retention, and cleanup. A probe may drive the full product surface for scenario fidelity; a durable test may not.

Durable admission is a verdict, not a side effect. Before delivery, run the **graduation review**: distill each scenario into the smallest set of tests that owns its state, adapter, and wiring responsibilities, then mark every change-period test **graduate** (committed at its authoritative seam in the project's durable lanes), **move/merge** (folded into an existing owner), or **discard**. Must-graduate: cross-scenario invariants, persistence/schema round-trips, public export surfaces, degradation mechanisms, regression guards for recorded incidents. Never-graduate: one-shot proof of a single spec clause, assertions of upstream-owned behavior, per-family copies of one mechanism. Before a discard dies with the worktree, pin the behavior it proved into the owning production module's comment, stating the current behavior itself rather than pointing at the test, and keep that comment current as the behavior changes. A scenario is not promoted merely because it exists, and a probe is not deleted merely because durable tests now exist: the reviewer needs both the scenario evidence and the proposed durable coverage.

**Retirement is the gate's mirror.** When the change retires an interface, route, or mechanism, find the durable tests and end-to-end chains that still exercise the retired behavior, delete or rewrite each affected one in the same change, and reconcile the coverage guards the project enforces as coverage moves. When a feature retires, retire its chain or test unless a distinct surviving end-to-end journey still covers the behavior; rewrite the surviving journey only, never a static default fallback.

## What a good durable test is

Tests verify behavior through public interfaces, not implementation details. A durable test names the contract and discriminating condition at its own seam. Its failure identifies one responsibility, its oracle is independent of the implementation, and its cost is justified by unique risk coverage.

A scenario test reads like a product journey; a contract test reads like the responsibility it owns. Both are semantic, and neither copies the other layer's infrastructure or oracle.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

## Translate scenarios into responsibilities

A scenario is context and acceptance intent, not a test template. Decompose it into:

- **Product outcome**: what a caller or user can observe.
- **State semantics**: transitions and invariants owned by a model, store, or controller.
- **Technical mechanism**: serialization, storage, transport, or another adapter responsibility.
- **Production wiring**: the minimal evidence that real composition connects these parts.

For example, "persist open tabs in browser local storage" does not make local storage a dependency of every tab UI test. Store/controller tests own open, close, and activation semantics without local storage. Persistence tests own the durable projection and rehydration with a memory `Storage`. A small number of production-wiring tests own real local storage and reload restoration.

Record the decomposition — the outcome, the ownership split, the durable placement, and material changes to it — where the project's workflow keeps such records: a ticket when the work has one, the main conversation otherwise.

## Trace the source footprint

Design supplies a direction and a candidate module map, not code-level changes. Orient to the actual source before the first slice, then let the footprint emerge through the loop.

- **Orient**: trace candidate modules into real code. Sketch the first contracts as a lightweight, evolving list rather than a complete upfront plan.
- **Discover through slices**: each tracer-bullet test targets one source-layer contract. Writing it traces the source and reveals related code; a contract relying on module B queues B's contract for a later slice.
- **Unique ownership**: each contract has one authoritative owner; other layers test only their own added state transition, adaptation, or wiring.

Take direction-level errors back to design. Cover missing related modules as slices discover them rather than gating the loop on exhaustive upfront enumeration.

## Seams: where tests go

A **seam** is the public boundary where behavior can be observed without reaching inside. Durable tests live at seams, never against internals. Probes may cross seams for scenario fidelity, but they do not replace durable ownership.

**Test only at pre-agreed durable seams.** Before writing durable tests, write down the seams under test and confirm them with the user. Give each proposed seam a one-line note on what it catches and what it misses. Confirm once per coherent scope; revisit only when ownership becomes ambiguous or a new public seam is proposed.

When the shape of an interface is itself in question (how deep the module is, where the seam belongs, what it should expose), call the Skill tool with "codebase-design" for the shared module, interface, depth, seam, adapter, leverage, and locality vocabulary.

## Anti-patterns

- **Implementation-coupled**: mocks internal collaborators, tests private methods, or verifies through a side channel (querying the database instead of using the interface). The tell: the test breaks when you refactor but behavior hasn't changed.
- **Tautological**: the assertion recomputes the expected value the way the code does (`expect(add(a, b)).toBe(a + b)`, a snapshot derived by hand the same way), so it passes by construction. Expected values must come from an independent source of truth: a known-good literal, a worked example, the spec.
- **Mock drift**: a boundary mock returns, raises, or writes something the real dependency never would, so the test passes against behavior that doesn't exist. Take the mock's behavior from an independent source of truth too: a recorded response, the dependency's docs or types, a contract test.
- **Horizontal slicing**: writes all tests first, then all implementation. Work in vertical slices instead: one test → one implementation → repeat, each test a tracer bullet that responds to what the last cycle taught you.
- **Mechanism leakage**: a scenario names local storage, a database, or HTTP, and unrelated state/UI tests inherit that infrastructure. Only the adapter and minimal wiring tests own the mechanism.
- **Scenario accumulation**: keeps every development probe as permanent regression coverage without unique ownership, diagnosis, or maintenance justification.

## Rules of the loop

- **Red before green.** Write the failing test first — as a scratch probe in the change's scratch area — then only enough code to pass it.
- **One slice at a time.** One seam, one test, one minimal implementation per cycle.
- **Refactor after every green.** Clean implementation and test code without changing behavior. Narrow the seam, remove duplicate setup, and consolidate fixtures while the design is still emerging; do not defer test design debt to review.
- **Graduate before delivery.** Account for every change-period test in the graduation review above; keep each probe runnable for review until its verdict is recorded.

The loop is complete only when every scenario has durable coverage ownership, every retained durable test has a distinct failure signal, and the reviewer can still execute the original scenario evidence.
