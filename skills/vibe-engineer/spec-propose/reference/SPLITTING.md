# Splitting an oversized change

When one change cannot be delivered as one coherent, archivable unit, split it into differential changes before implementation starts; do not create an umbrella change that never archives.

## When to recommend a split

Recommend splitting when one or more of these signals appear before implementation starts:

- The change has two or more independently user-observable outcomes, each with its own demo or acceptance story, and none needs the others to be useful.
- It spans multiple capabilities or disjoint requirement sets that can be archived in a clean sequence; no single requirement snapshot needs all of them at once.
- Draft tasks or tickets naturally separate into groups with weak cross-edges, where one group is a prerequisite or can land first without blocking the rest.
- Different parts need separate design approval, an ADR, or different verification surfaces, or carry materially different risk, so reviewing and archiving them together would hide a decision.
- A first vertical slice cannot be described as one end-to-end change that fits a fresh context without depending on unfinished work from another slice.

Do not split just because the diff is large, many files change, or a wide refactor touches many call sites. Keep one change when:

- the parts share one contract or requirement that must change atomically (for example a breaking combination);
- a wide refactor must land as one architectural change (its expand–contract batches are tickets, not separate changes);
- no slice is independently observable and archivable;
- splitting would duplicate spec claims or force a successor to formalize against an undelivered baseline.

- Keep the original change as the first deliverable slice when practical; shrink its proposal, design, target requirement files, index links, and tasks to that slice. If the first slice needs a different name, rename it through the normal revision path and update active references.
- Create each later slice as its own change with committed `spec-explore` exploration/design and its own `spec-propose` artifacts. In its `proposal.md`, declare dependencies on earlier slices with `Change dependencies:` followed by backticked change names (for example `slice-a`, `slice-b`); independent slices omit the dependency.
- Every slice is independently deliverable and archivable. Split along observable outcomes or capability boundaries, not implementation layers, and re-check current specs and active changes so the same behavior is not claimed twice.
- Write a successor's target snapshots against the delivered baseline after its dependencies. Research may prepare earlier, but formalize overlapping target specs only after the dependency archives or after refreshing stale-base/reconcile.
- If tickets were already published before implementation starts, do not silently reuse the old graph: confirm with the user, supersede the old coordination and implementation tickets through the tracker, then publish a graph for each split change.
- Once implementation has started, do not return to planning to split: use the `implement-spec` drift loop to shrink the current change to a delivered slice with user approval, finish and archive it, and start later slices as dependent follow-up changes.
