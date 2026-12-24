# Splitting an oversized change

Use this reference before `spec--implement-0` is published. Split only when the result is a set of coherent, archivable changes; do not create an umbrella change that never archives. After publication, the implement lock applies: use the `implement-spec` drift loop to shrink the current change with user approval, finish and archive it, and start later slices as dependent follow-up changes.

## Decide whether to split

A valid slice delivers a complete observable or verifiable outcome and can be archived once its `blocked_by` dependencies have archived. Sequential slices are valid; implementation layers are not.

Treat these as split signals, not automatic triggers:

- Two or more independently useful outcomes each have their own demo or acceptance story.
- Multiple capabilities or disjoint requirement sets can archive in a clean sequence; no single requirement snapshot needs all of them at once.
- Draft tasks naturally separate into groups with weak cross-edges, and a coherent prerequisite group can archive before the rest.
- Parts need separate user approval or carry materially different risk or verification surfaces, so reviewing and archiving them together would hide a decision.

Do not split just because the diff is large, many files change, or a wide refactor touches many call sites. Keep one change when any of these vetoes applies; they override the signals above:

- The parts share one contract or requirement that must change atomically.
- A wide refactor must land as one architectural change; its expand–contract batches are tickets, not separate changes.
- The slices would duplicate spec claims instead of partitioning ownership of the behavior.

## Apply an approved split

1. **Approve the cut.** Present each slice's outcome, requirement and task ownership, and `blocked_by` dependencies. End when the user explicitly approves the cut and every original requirement and task belongs to exactly one slice.
2. **Shrink the original and re-earn its evidence.** Keep the original change for one existing slice, preferably the first deliverable, and shrink its proposal, design, target requirement files, index links, and tasks to that selected slice. If the selected slice needs a different name, rename it through the normal change-stage revision path and update active references. Shrinking is a material scope change, so the original change re-runs its evidence loop for the slice (SPEC-INTERVIEW steps 4–8): at least one exploration round scoped to what the slice alone now claims, the `grilling` offer surfaced, the shrunken design re-confirmed through `interview`, and a gate-1 commit for the new records. Pre-split records stay valid where the slice still claims them; the shared pre-split design is a candidate this round verifies. End when the artifacts claim only the selected slice and the re-earned loop has closed through gate 1.
3. **Record the chain; create no change directories.** The split's output is the dependency chain: the original change's proposal names every later slice and its order, and each successor declares its own `blocked_by` when its proposal is scaffolded inside its own loop. A successor is born only after its direct dependencies have archived, through the normal entry (SPEC-INTERVIEW steps 1–8): it explores the delivered baseline itself and lists every direct, non-redundant prerequisite change in `blocked_by`, including prerequisites outside the split; omit transitive dependencies; slices with no change prerequisites use `blocked_by: []`. End when the chain is recorded and no slice claims another slice's outcome.
4. **Formalize against delivered baselines.** After the chain is recorded, the original change continues through SPEC-INTERVIEW steps 9–13 on its shrunken scope, and each successor runs its own loop when born. A successor whose target specs do not overlap its dependencies may formalize when ready. For overlapping target specs, wait until every spec-overlapping `blocked_by` dependency has archived; then read the delivered baseline, write complete target snapshots, reconcile target drift, and validate before the formalization commit. End when each started change is either formalized against the current delivered baseline or remains in `change` with `draft: true` and its effort's `state.md` `next` records the remaining formalization prerequisites, and every unstarted slice waits in the recorded chain for its dependency to archive.
