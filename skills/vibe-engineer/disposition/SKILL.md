---
name: disposition
description: Evaluate one in-flight delivery candidate and return its category and outcome (current, deferred, wontfix) with routing and landing. Use when dispositioning a candidate or landing a deferred or wontfix candidate.
---

# Disposition

Evaluate **one in-flight candidate at a time** during a delivery and decide whether it is done now, later, or never. The caller is the vibe-mode coordinator.

## Single-candidate process

1. **Gather context.** Read the candidate record (summary, evidence pointer, reason, impact, blockers), the current change contract, the round's tickets, and the relevant code at the current delivery state. Use the domain glossary and ADRs to name the behavior. Run two checks: (a) **already covered**: search the change contract, round tickets, and code for the requested behavior or an existing fix, reporting where you looked; (b) **prior ruling**: read project-home `out-of-scope/*.md` and surface any matching record. End when you can state what the candidate asks, whether it is already covered, and any prior ruling.

2. **Verify the claim.** Check the claim against the delivery evidence and the current code. Reproduce a bug from its evidence pointer and run the failing test or command; observe the current behavior an enhancement would change. Report confirmed (with code path), refuted, or insufficient evidence. For failing-test claims, capture the failure signature before attributing a mechanism; keep unconfirmed attribution out of the ticket body or issue report. End when the claim is confirmed, refuted, or marked insufficient evidence; for a confirmed defect, its origin (introduced by this change vs pre-existing) is settled.

3. **Recommend.** Tell the user your category (`bug` or `enhancement`) and outcome (`current`, `deferred`, or `wontfix`) with reasoning, the verified evidence, and the defect origin or scope impact. End when the user confirms or revises the category and outcome.

4. **Grill (if needed).** When landing the outcome needs a behavior or domain decision, call the Skill tool twice, for `grilling` and `domain-modeling`, and grill it a round of questions at a time, sharpening domain terms and updating the owning domain glossary, architecture, or ADRs inline as decisions land. End when every decision needed to land the outcome is settled.

5. **Land the outcome and return the result.** Land the outcome per the routing table and return the compact result; the coordinator records the disposition and exit in the candidate registry. For `current`, the caller handles slicing and publication after this skill returns. End when every non-current outcome has its self-contained destination artifact and the compact result carries the final disposition, category, exit, and summary.

## Outcome and routing

Each evaluation returns one compact result:

```text
Disposition: current | deferred | wontfix
Category: bug | enhancement
Exit: ticket:<ticket-id> | issue:#<n> | idea:<file-name> | out-of-scope:<path> | none
Summary: <one-sentence candidate summary>
```

`current` goes into this delivery as a ticket and is not routed by the table below. Before ticket publication its Exit is `none`; the caller slices it through `ticket-tracker` planning, publishes it with `apply-plan`, and then records the exit ticket id. Every deferred or wontfix candidate gets its exit from this routing table:

| Outcome | Exit | Destination | Follow-up |
|---|---|---|---|
| `deferred bug` | `issue:#<n>` | Gitea issue via `gitea-cli` with label `bug` and a self-contained body carrying the summary and repro/evidence | todo awaiting adoption as a change source |
| `deferred enhancement` | `idea:<file-name>` | Idea file `notes/idea/YYYY-MM-DD-<slug>.md` (template, `description:` field, and dedup search rules in the `project-docs` skill): self-contained; several enhancements may combine into one idea or one may split into several; no source, change, or candidate pointers; a human owns `ROADMAP.md` | explored via the vibe-mode `change` stage into a change |
| `wontfix enhancement` | `out-of-scope:<path>` | `out-of-scope/<concept>.md` ([reference/OUT-OF-SCOPE.md](reference/OUT-OF-SCOPE.md)) | — |
| `wontfix bug` | `issue:#<n>` or `none` | Close the existing issue via `gitea-cli`; when no issue exists, create none | — |

Constraints on landing an outcome:

- A candidate first judged `bug` may turn out to be `enhancement`; re-judge the category and route by the new category.
- Externalize only pre-existing defects: a defect introduced by the current change is fixed in this delivery and cannot be deferred.
- Persistent artifacts (tickets, comments, ideas, issues, out-of-scope records) never record candidate ids; the arrow points from candidate to persistent exit only.

## Candidate registry

The candidate registry is `progress/vibe/<effort-id>/candidates.md`, owned by `vibe_state.py`; [vibe-mode/reference/STATE.md](../vibe-mode/reference/STATE.md) owns its record fields and commands. This skill evaluates the candidate and returns the compact result; the coordinator writes the returned disposition and exit into the registry.
