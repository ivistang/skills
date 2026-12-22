---
name: tdd
description: Test-driven development. Use when the user wants to build features or fix bugs test-first, mentions "red-green-refactor", or wants integration tests.
---

# Test-Driven Development

TDD is the red → green → refactor loop. It produces two different outputs: executable scenario evidence for the current development and review, and durable tests that protect project health. Do not confuse their quality bars or lifecycles. Read `CODING_STANDARDS.md` before implementing; any UI change must follow the reuse checklist in its UI 改动 section. Use `CODING_STANDARDS.md`「测试判断」「Acceptance 设计」「Story 设计」for test-layer ownership and root `DEVELOPMENT.md` and `package.json` scripts for test command selection before adding scenario probes or changing test placement.

When exploring the codebase, read the project domain glossary (via the root glossary map; if it exists) so test names and interface vocabulary match the project's domain language, and respect ADRs in the area you're touching (indexed by the architecture map).

## Scratch-first tests and the graduation gate

Before creating scenario probes, call the Skill tool for "scratch" and initialize the current checkout. **Tests are born ephemeral and earn permanence at graduation**: every test written during a change — scenario probes and contract red tests alike — starts under the change's `.scratch/local/tests/` and runs on the source track (`node --test --conditions source`; cross-package imports resolve to current src through the `source` export condition, no dist wait). Probes may drive the full product surface to preserve scenario fidelity, reproduce a bug, and help the implementer and reviewer understand the change. Keep them in the implementation worktree until the merger copies the specified directory into the integration worktree; scratch never travels through Git.

Durable tests are engineered assets, and admission is a verdict, not a side effect. Before PR ready, run the graduation review: distill each scenario into the smallest set of tests that owns its state, adapter, and wiring responsibilities, then mark every change-period test **graduate** (committed at its authoritative seam in the package's durable lane), **move/merge** (folded into an existing owner), or **discard** — before a discard dies with the worktree, pin the scenario behavior it proved into the owning production module's comment (English, states the current behavior itself; never a reference to the test, which rots with the worktree), and keep that comment current as the behavior changes. The verdict and result stay in the ticket either way. Must-graduate: cross-scenario invariants, persistence/schema round-trips, public exports surfaces, degradation mechanisms, regression guards for recorded incidents. Never-graduate: one-shot proof of a single spec clause, assertions of upstream-owned behavior, per-family copies of one mechanism. A scenario is not promoted merely because it exists, and a scratch probe is not deleted merely because durable tests now exist: the reviewer needs both the scenario evidence and the proposed long-term coverage.

Stories take graduation-first admission: write the ticket ledger entry (owner component + browser-observable reason, per `CODING_STANDARDS.md` Story 设计) before the story itself; spec-clause evidence belongs to the node lane, not the browser lane.

**Retirement check is the graduation gate's mirror.** When this change retires an interface, route or mechanism, establishes an authoritative lower-layer test for behavior an acceptance criterion still re-proves, or replaces an old driver surface with a formal page, search `apps/web/acceptance/manifest.ts` for the affected criteria and re-run each through the admission gates (`CODING_STANDARDS.md`「Acceptance 设计」). A criterion that no longer passes retires in this ticket — criterion deleted, guards and census reconciled — unless the ticket is a locked-contract slice; then record `Retirement candidates: <scenario-id> → new lower owner <file:test>` in a ticket comment for the change's close-out to settle. When a feature retires, retire its criterion unless a distinct surviving end-to-end journey still passes the gates; rewrite the surviving journey only, never a static default fallback.

## Translate scenarios into responsibilities

A scenario is context and acceptance intent, not a test template. Decompose it into:

- **Product outcome**: what a caller or user can observe.
- **State semantics**: transitions and invariants owned by a model, store, or controller.
- **Technical mechanism**: serialization, storage, transport, or another adapter responsibility.
- **Production wiring**: the minimal evidence that real composition connects these parts.

For example, "persist open tabs in browser local storage" does not make local storage a dependency of every tab UI test. Store/controller tests own open, close, and activation semantics without local storage. Persistence tests own the durable projection and rehydration with a memory `Storage`. A small number of production-wiring tests own real local storage and reload restoration.

Leave an accessible execution record of the decomposition. With an implementation ticket, the implementer records its own product outcome, source footprint, state/mechanism/wiring ownership, durable test placement, and public-spec impact in that ticket's comments. The coordinator ensures the record exists; the spec coordination ticket carries only cross-ticket conflicts, ownership coordination, or final summaries with pointers. Without tickets, show the decomposition explicitly in the main user conversation even when a spec change exists; do not hide it in agent reasoning or a subagent report. Record the initial coherent decomposition and material changes, not every red-green cycle. The PR carries the final mapping. Ticketless communication does not pause work unless a public-contract conflict or established architectural-direction change needs user confirmation.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

## What a good durable test is

Tests verify behavior through public interfaces, not implementation details. A durable test names the contract and discriminating condition at its own seam. Its failure identifies one responsibility, its oracle is independent of the implementation, and its cost is justified by unique risk coverage.

A scenario test reads like a product journey; a contract test reads like the responsibility it owns. Both are semantic, but neither copies the other layer's infrastructure or oracle.

## Trace the source footprint

Design supplies a direction and a candidate module map, not code-level changes. Orient to the actual source before the first slice, then let the footprint emerge through the loop.

- **Orient**: trace candidate modules into real code. Sketch the first contracts as a lightweight, evolving list rather than a complete upfront plan.
- **Discover through slices**: each tracer-bullet test targets one source-layer contract. Writing it traces the source and reveals related code; a contract relying on module B queues B's contract for a later slice.
- **Unique ownership**: source footprints reveal candidate owners. Each contract has one authoritative owner; other layers test only their own added state transition, adaptation, or wiring. Never copy the owner's oracle into every layer the scenario crosses.

Take direction-level errors back to design. Cover missing related modules as slices discover them rather than gating the loop on exhaustive upfront enumeration.

## Seams: where tests go

A **seam** is the public boundary where behavior can be observed without reaching inside. Durable tests live at seams, never against internals. Scratch probes may cross seams for scenario fidelity, but they do not replace durable ownership.

**Test only at pre-agreed durable seams.** Before writing durable tests, write down the seams under test and confirm them with the user. Give each proposed seam a one-line note on what it catches and what it misses. Confirm once per coherent scope; revisit only when ownership becomes ambiguous or a new public seam is proposed.

When the shape of an interface is itself in question, call the Skill tool with `codebase-design` for the shared module, interface, depth, seam, adapter, leverage, and locality vocabulary.

## Anti-patterns

- **Implementation-coupled**: mocks internal collaborators, tests private methods, or verifies through a side channel. The test breaks when refactoring leaves behavior unchanged.
- **Tautological**: recomputes the expected value the way the implementation does. Expected values come from an independent source of truth: a known-good literal, worked example, or spec.
- **Horizontal slicing**: writes all tests first, then all implementation. Work in vertical slices instead: one test → one implementation → repeat.
- **Mechanism leakage**: a scenario names local storage, a database, or HTTP, and unrelated state/UI tests inherit that infrastructure. Only the adapter and minimal wiring tests own the mechanism.
- **Scenario accumulation**: keeps every development probe as permanent regression coverage without unique ownership, diagnosis, or maintenance justification.

## Rules of the loop

- **Red before green.** Write the failing scenario probe or contract test first — in the change's scratch area — then only enough code to pass it. A bug observed at the product surface may first be reproduced there; distill the durable regression to the smallest owning seam and graduate it before delivery.
- **One slice at a time.** One seam, one test, one minimal implementation per cycle.
- **Refactor after every green.** Clean implementation and test code without changing behavior. Narrow the seam, remove duplicate setup, and consolidate fixtures while the design is still emerging; do not defer test design debt to review.
- **Graduate before PR ready.** Account for every change-period test in the graduation review: graduate for unique value, move to its authoritative owner, merge with an existing owner, or discard as redundant. Keep the scratch probe for review and record its path, command, result, graduation verdict, and mapping to durable coverage.
- **Clean up after acceptance.** Remove the scratch directory only through the owning project home `changes/archive` path, spec-ticket closure, or explicit cleanup after the PR is accepted. Run durable tests and quality gates before completing that cleanup.

The loop is complete only when every scenario has durable coverage ownership, every retained durable test has a distinct failure signal, and the reviewer can still execute the original scenario evidence.
