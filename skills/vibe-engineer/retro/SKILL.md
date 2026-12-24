---
name: retro
description: "Conduct a retrospective on a coding session or change workflow from durable evidence and route improvements to repository structure or agent-environment documentation and skills."
---

The user has asked for a **retrospective**. Reconstruct what happened from durable records first, find improvements to the agent's environment or workflow, and route each candidate to the layer that owns it. Do not edit repository or skill files without the user's approval.

At entry, load `repo-verifier`. Candidate evaluation, routing, and reports below use its `check` and `gate` terms and gate map directly.

## Inputs

Read the durable records for the session or change before the transcript:

- `vibe-mode` state, pending lessons, and runbook lessons when this workflow is tracked;
- change artifacts: proposal, design, target specs, tasks, `spec-delta.md`;
- tickets and comments: Decomposition, Pre-merge review, Merge verification, Contract decision;
- PR, CI, quality-gate output, and scratch probe/report pointers;
- the session transcript or logs for conversation friction, repeated questions, context pressure, and tool economy — not as the sole evidence for behavior claims.

If the user names a session or change, use that one; otherwise default to the current session and active change.

## Evaluate

Look for concrete candidates in these categories, each supported by an evidence pointer:

- **Spec and change workflow**: ambiguous requirements, missing scenarios, late contract drift, bad split, stale baseline, frontier/state confusion, missing handoff.
- **Ticket and proof quality**: unverifiable acceptance criteria, false-green or missing evidence, decomposition mismatch, test-layer or graduation/retirement gaps, role overlap between ticket review and final review.
- **Checks and gate placement**: a failure an existing or unwired check could catch, a check that only runs when hand-invoked, or a rule placed on the wrong gate; apply `repo-verifier`'s gate map before proposing a new check.
- **Standards and documentation**: judgment calls and review criteria that belong in `CODING_STANDARDS.md` or the owning domain/architecture doc.
- **Skills and steering**: steps, guardrails, references, scripts, or AGENTS instructions that caused wrong turns, redundant work, no-ops, or hidden context; navigation pointers that are missing.
- **Tool economy and information access**: expensive or repeated tool calls, missing scripts, evidence that was hard to retrieve, logs or read-only information access that should be provided.

## Route candidates

Each candidate has exactly one primary destination. Never route skill edits through a project ticket, spec change, or archive.

- **Repository structure** (stored in `retro.json` as `destination: repo-verifier`) → place the rule into its owning tool config, root recipe, test layer, or standards section per `repo-verifier`'s steps and gate map.
- **Project documentation** → the owning repository document (`CODING_STANDARDS.md`, domain/architecture docs, `docs/`, AGENTS instructions) through the repository's normal documentation flow; keep it separate from skill edits. (Stored in `retro.json` as `destination: project-docs`, a label unrelated to the `project-docs` lookup skill.)
- **Agent-environment skills** → direct skill maintenance: edit the affected `SKILL.md`, reference, or script in the project's untracked skill directories using the `writing-for-agents` skill. Do not create a ticket, spec change, or archive entry for a skill improvement, and do not mix skill files with project artifacts. Validate references/scripts and report the changed paths.

Mechanical rules go into an existing check gate; judgment rules go into the owning standards section. A skill step that only repeats an existing authority should point to that authority instead.

## Admission and deduplication

- Do not duplicate an existing check, standards rule, skill instruction, pending lesson, or runbook lesson.
- Mark a candidate as lesson-worthy when the same failure class occurred at least twice with independent evidence and is worth encoding as a gated check, standards rule, or runbook lesson. In vibe-mode, the caller records it with `vibe_state.py lesson-add` in the effort lesson ledger (rules in `vibe-mode/reference/LESSONS.md`) rather than duplicating it as a retro candidate; outside vibe-mode, report it as a normal retro candidate carrying both occurrence pointers. Do not keep a separate retro lesson backlog.
- A single occurrence can still be proposed as a normal repository change or skill edit when the user judges the fix worthwhile; it does not enter the lesson ledger merely because retro found it.

## Report

Present candidates in severity order with:

- the evidence pointer and observed failure;
- category;
- destination layer (`repo-verifier`, project docs, or skill maintenance);
- concrete proposed action and how it will be verified;
- whether it is repeated evidence or a one-off.

Present candidates only. This skill does not edit repository or skill files, record dispositions, or change workflow state; the calling workflow decides which candidates to apply and owns their completion.

## Reference

**Implementation vs review context**: implementation agents carry the most context pressure (exploration, code, debugging); review agents mostly inspect a diff/report. Put enforcement in automated checks and review-side standards where possible, not in more implementation-time prose.
