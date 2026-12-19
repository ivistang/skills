---
name: repo-verifier
description: Run, add, or maintain this repository's verifiers — development-stage code tests and rule documents for code quality and repository behavior.
---

# Repository verifiers

A verifier is code quality control and repository behavior control: it exists to stop a class of failure from recurring, and it runs as **development-stage process evidence**.

## Operating principles

- **Encode lessons in structure.** A verifier exists because a structural guard beats repeating an instruction; make the violated contract executable or, only when judgment cannot be coded, state executable steps in a rule document.
- **Build the lever.** Prefer the smallest deterministic guard or documented procedure that reviewers can rerun; do not build a framework or keep hand-running the same check.
- **Prove it works.** Test the real repository state and deliberately break it to confirm the guard goes red; a rule document's expected observation must match the real surface, not a proxy.
- **Fix root causes.** Start from a failure class that can recur and place coverage in the surface and topic that own it; keep scope and exclusions explicit so drift is visible.
- **Make operations idempotent.** Guards read current repository state, exit nonzero on violation, and produce the same result on rerun; maintenance converges the verifier toward the current contract.

## Two forms

Verifiers take two forms: code tests and rule documents. Code tests are formal verification: executable current-repo-state guard scripts that run directly against the repository and fail loudly when a contract is violated. Rule documents state written standards for judgments that cannot be coded, read and applied by agents and reviewers rather than executed.

- **Code tests** — an executable current-repo-state guard script, run by the surface entrypoint. Guard scripts run directly with the project's runtime from the repo root and exit non-zero with clear diagnostics on violation; they never use a test runner, and they do not test themselves.
- **Rule documents / procedures** — written standards for judgments that cannot be coded, read and applied by agents and reviewers. A rule document that verifies a judgment states executable steps with the expected observation; point at existing authoritative documents instead of restating them, and keep full text under `verifier/` only for a procedure with no existing home.

## Layout: surfaces, then procedures and code tests

```text
verifier/
  index.md                  # authoritative list of surfaces and their entries
  <consumer surface>/       # grouped by consumer surface (who runs it, when), e.g. coding-standard, development-rule
    index.md                # run recipe, reading results, procedures and code-test tables
    run.ts                  # project-defined entrypoint: listed code-test guards in order, stops on first failure
    procedures/
      <procedure>.md        # one written rule/procedure document, no executable guard
    code-tests/
      <topic>/              # verification topic at most one level deep, e.g. package-boundaries
        index.md            # every file's role and usage
        <running script>
```

## Index templates

Keep each index to one screen: the goal sentence, the run recipe, and the tables.

Surface `index.md`:

<surface-index-template>
# <Surface Title>

## Description

One sentence defining the failure this surface prevents.

## Run

The project-defined command that runs this surface's guard entrypoint.

One sentence: what a red segment means and where to look.

## Procedures

| Procedure | Prevents |
|---|---|
| [`procedures/<procedure>.md`](procedures/<procedure>.md) | <one line> |

## Code tests

| Topic | Prevents |
|---|---|
| [`code-tests/<topic>/`](code-tests/<topic>/index.md) | <one line> |
</surface-index-template>

Code-test topic `index.md`:

<topic-index-template>
# <Topic Title>

## Description

One sentence defining the failure this topic prevents.

## Files

| File | Role |
|---|---|
| `<file>` | <one line: what it does and its call site> |
</topic-index-template>

## Adding or maintaining a verifier

Read [reference/ADDING.md](reference/ADDING.md) when adding a verifier, or [reference/MAINTAINING.md](reference/MAINTAINING.md) when a repository or contract change may have left an existing verifier stale.
