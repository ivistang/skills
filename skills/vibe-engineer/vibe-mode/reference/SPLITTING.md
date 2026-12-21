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
2. **Shrink the original.** Keep the original change for one existing slice, preferably the first deliverable, and shrink its proposal, design, target requirement files, index links, and tasks to that selected slice. If the selected slice needs a different name, rename it through the normal change-stage revision path and update active references. End when the original change's artifacts claim only the selected slice.
3. **Establish successors.** Create each later slice through the change stage and commit its exploration records and confirmed design at gate 1. When its proposal is scaffolded, list every direct, non-redundant prerequisite change in `blocked_by`, including prerequisites outside the split; omit transitive dependencies. Slices with no change prerequisites use `blocked_by: []`. End when every successor has a committed exploration gate, its proposal carries complete and minimal direct dependencies, and no slice claims another slice's outcome.
4. **Formalize against delivered baselines.** After the split is established, each change continues its own formalization independently. A successor whose target specs do not overlap its dependencies may continue when ready. For overlapping target specs, wait until every spec-overlapping `blocked_by` dependency has archived; then read the delivered baseline, write complete target snapshots, reconcile target drift, and validate before the formalization commit. Research and design may prepare earlier. End when each successor is either formalized against the current delivered baseline or remains in `change` with `draft: true` and its effort's `state.md` `next` records the remaining formalization prerequisites, including any dependency wait.
