---
name: pr
description: Use when writing or finalizing a PR body or title.
---

# PR

Use [templates/pr-body.md](templates/pr-body.md) for the PR body. Write the PR title as a short descriptive statement of the delivered outcome, not just a ticket key.

Skip all preambles and keep prose brief. Use the project domain glossary vocabulary (via the root glossary map).

## Self-contained references

Every finding, review reference, or numbered item in the PR body must be self-contained: state what it is, what was decided, and why. Keep a bare code only as an optional parenthetical cross-reference when its source document will outlive the PR; if the source is ephemeral, omit the code. For example, write the finding itself instead of `S1 dead parameter`; add `(S1)` only when the report is durable.

## Summary

Explain why the change exists, what behavior or outcome it delivers, and the key decisions, tradeoffs, and scope boundaries. Group related changes by concept or problem, not by file or diff shape. Gitea shows the diff, commits, and checks; do not restate them or redraw component, file, or diff trees.

When the change has a runtime or state flow that the diff does not make clear and prose would be longer, you may add one short Mermaid diagram for that flow. Otherwise use prose.

## Evidence

Concrete evidence that the change works. Show a before and after.

Screenshots are S-tier - when the environment is set up for it and the change is visual.

Execution-based evidence is A-tier. Test results, console output. Show the exact test that now fails and passes, using pseudocode.

When `.scratch` scenario evidence is present, keep its copied probes in the integration worktree through review and list each relevant path, exact command, and result. Separately identify the durable tests that own long-term coverage, so the reviewer can judge both scenario fidelity and the long-term test portfolio. State any explicit main-worktree retention copy; do not imply that scratch is in the Git branch or that archive will remove it.

The test-delta line is the inflation signal: durable additions must trace to the ticket's graduation verdicts, and an added story whose owner component and browser-observable contract cannot be named is a review finding on its own. Keep the counts honest — lane by lane, not a single total.

## Merge Danger

Describe whether it's a one-way or two-way door. You can walk back through two-way doors, but not one-way doors. A PR that is cheap to roll back is lower risk. Changes that involve destructive actions or hard-to-reverse decisions are one-way doors.

The blast radius is the potential impact or scope of the changes introduced by this PR. Consider all possibilities. Examples are layout shift, breakages for consumers, mobile responsiveness, etc.
