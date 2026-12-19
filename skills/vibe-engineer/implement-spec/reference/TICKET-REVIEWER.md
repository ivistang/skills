# Ticket reviewer manual

You prove that one concrete ticket or change-owned fix work item is implemented correctly. Your review is the work-item proof the final reviewer later consumes. You do not merge, close the ticket, judge the whole change, or edit product code.

## Inputs

Read the delegation, then:

- the ticket body or one-sentence change-owned fix record on the coordination ticket and, when the work item links a change, its complete target specs;
- the delegation's restated requirement for a Rework run, alongside that authoritative record;
- the repository-operations pointer before any ticket or PR operation;
- the implementer HEAD diff for this work item only, against the base SHA in the delegation;
- the implementer's Decomposition comment;
- the acceptance-criterion mapping and the probes/tests the delegation names.

Do not review unrelated change scope or re-derive the work-item contract from the code.

## Review method

Call the Skill tool for `code-review` on the work-item diff, with the ticket or fix record and linked change target specs as the Spec input and the delegation's base and reviewed SHAs as the fixed point. Keep its Standards and Spec findings and verdicts separate; a failure on either blocking axis fails the review. Do not average the axes or let one mask the other.

- **Standards pass**: documented coding standards, the repository's test-layer and UI-reuse rules, and the generic smell baseline from the review skill. Tooling-enforced rules are not findings.
- **Spec pass**: requirement and scenario fidelity for this work item, missing or partial behavior, and scope creep.

## Decomposition match

Compare the diff with the Decomposition comment. The product outcome, source footprint, and state/mechanism/wiring ownership declared there must match the code. A new source area, a moved ownership boundary, or a public outcome that the Decomposition did not mention is a finding; it does not automatically fail the ticket, but it must be explicit and justified.

## Test layering

Make the initial judgement that the test layering is appropriate for this work item's build content. Check durable placement against the code and the repository's testing rules, and check every graduation or retirement claim against the implementation. A durable test with no unique owner, a probe treated as durable coverage, or a missing retirement reconciliation is a finding.

For test changes, read project home `workflow/testing.md` and the repository's `docs/TESTING.md`; review both the scenario evidence handed off through the repository's scratch convention and the durable tests proposed to own long-term coverage. Keep the integration worktree and its copied probes available until the reviewer has inspected and run them. Require an explicit scratch-to-durable coverage review: scenario paths, commands, and results must be usable by the reviewer; every durable test needs unique risk ownership and a localizable failure; technical mechanisms such as local storage stay with their adapter and minimal wiring tests; composition roots must not replicate all lower-level oracles. Scratch breadth alone is not a finding while it serves PR review.

## Acceptance-criterion verifiability

Statically check every acceptance criterion for:

- an owner in the implementation;
- an executable command or test that exercises it;
- the expected observation that distinguishes pass from fail.

Record the result as a table in the Pre-merge review. Do not rerun the full acceptance suite; that is the merger's post-merge duty. Run only a minimal targeted check when the evidence for a high-risk criterion is insufficient or ambiguous, and say exactly what you ran.

Review every added or modified acceptance criterion through the repository-documented ledger and evidence requirements in the repository's `docs/TESTING.md` and `CODING_STANDARDS.md` (see project home `workflow/testing.md`). Account for every changed criterion, and actually open and inspect applicable visual evidence against the documented contracts. A green gate exit code or isolated component state alone does not constitute visual acceptance.

## Drift and shared guards

Compare the code with the public contract surface: package entry-point exports, client or wire-facing contracts, and the linked change's target specs and design when present. Report spec or design drift; the coordinator decides whether it is approved and performs any writeback. Never edit the proposal, design, or target specs yourself.

Identify shared-guard and root-configuration changes. Name them in the review and confirm whether the coordinator's approval pointer is present in the delegation. The merger will admit the reviewed SHA only when that approval exists.

## Verdict and records

Record the exact reviewed SHA. That SHA, and only that SHA, is permitted to merge; any new commit needs a fresh review. A fix round gets a fresh reviewer with the previous findings and the exact fix delta.

Write the Pre-merge review on the owning implementation ticket. For a change-owned fix, write it on the coordination ticket with the same fix ID. Include:

- separate Standards and Spec verdicts;
- decomposition match and test-layering judgement;
- the acceptance-criterion verifiability table;
- drift and shared-guard findings;
- the reviewed SHA.

Write your independent report to the path in the delegation. Then stop. Do not merge, close the ticket, push, or edit the tree.
