---
name: proof-review
description: "Review a set of claims against the proof supplied for them: does the evidence demonstrate the claimed behavior, cover likely failure modes, come from a trustworthy and correctly scoped source, and justify decision points? One reviewer reports claim-by-claim verdicts and explicit missing proof. Use when reviewing proof of work, a verification handoff, acceptance evidence, or claims that should be backed by observed results."
---

Review the proof supplied for a set of claims instead of inferring success from a change or its description.

Proof is the smallest trustworthy evidence that the claimed behavior changed as intended and that the likely failure mode was covered. It can be failing and passing tests, screenshots, videos, logs, traces, benchmark output, design notes, or a concise acceptance checklist. Proof must fit the risk: do not demand heavyweight artifacts for tiny changes.

## Process

### 1. Pin the claims, failure modes, and decision points

Collect the claims the proof must establish: requirements, acceptance criteria, quality constraints, scope boundaries, expected behavior, and the decision points that need justification. Name the likely failure modes and boundary or negative cases for each claim.

If claims are missing, ask for them. Establish what proof is proportionate to the risk; a small low-risk change needs only the smallest trustworthy evidence, while a high-risk or hard-to-reverse change needs direct evidence of the risk it carries.

### 2. Inventory the proof

For every claim, list the supplied evidence and its pointers: test or command plus result, log excerpt, screenshot or video, trace, benchmark output, design note, acceptance checklist, or review record. For each artifact record:

- source and producer;
- revision, environment, and scope it covers;
- what observation it actually shows;
- missing evidence and why it is unavailable.

Do not treat the implementation diff, a change description, or the author's summary as proof by itself.

### 3. Review each claim

Judge each claim against its evidence:

- **Demonstration**: the evidence shows the claimed behavior, not merely that code exists or a tool ran.
- **Coverage**: the evidence covers the likely failure mode and important negative, boundary, or error path; a passing happy path alone may be partial.
- **Trust and scope**: the evidence comes from the real artifact or surface, the correct revision and environment, is reproducible, and is independent enough of self-report. Compilation, a mocked surface, or an isolated component example does not prove the end surface.
- **Decision points**: choices, tradeoffs, and departures from the expected approach are justified by evidence or explicit reasoning, not only by the implementation.
- **Scope**: the demonstrated behavior stays within the claim or contract boundary; flag unapproved expansion and material scope that the proof does not address.
- **Proportion**: the amount and kind of evidence match the change's size, risk, and expected failure mode.

Quote the relevant evidence line or observation for every finding, and label what is observed versus inferred.

### 4. Resolve gaps minimally

When evidence is ambiguous or insufficient for a high-risk claim, request the exact missing proof or run the smallest independent check that settles it. Record the command or observation and its result. Do not reconstruct success by reviewing the code diff; diff review belongs to a separate code review.

### 5. Report

Present a claim-to-evidence table:

| claim | proof | observed result | verdict |
|---|---|---|---|

Use these verdicts:

- **proven**: the evidence demonstrates the claim and covers its likely failure mode;
- **partial**: the evidence demonstrates part of the claim or a narrower path;
- **missing**: no adequate evidence was supplied;
- **untrustworthy**: the evidence is a proxy, stale, out of scope, or cannot be tied to the claimed revision or surface.

Then list decision-point findings, missing proof, and a one-line summary naming the worst gap. Keep the report separate from any code-review Standards and Spec axes; the caller may layer role-specific requirements on top.

## Guardrails

- Never invent evidence, links, commands, or observed results.
- Missing proof is an explicit finding; do not infer success from the diff, a summary, or a check that only exercised a proxy.
- Review the evidence and decision points, not only the implementation.
- Proof review supplements code review; it does not replace a diff review and must not turn into a full re-review of code.
