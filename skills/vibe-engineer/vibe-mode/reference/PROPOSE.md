# Propose stage

Use this reference when `state.md` has `stage: propose`.

1. Pass the committed explore record or revision request, current change pointer, and user decisions to `spec-propose`.
2. Let `spec-propose` own proposal, design formalization, sparse target specs, numbered tasks, split decisions, validation, stale-target reconciliation, and scoped commits.
3. Record the committed change, validation result, remaining conflicts, and next action in `state.md`.

The stage returns when the change is formalized with no `draft: true` design, numbered tasks exist, validation and stale-base checks are clean, or when a design question requires another `propose` round or a return to `explore`. A completed formalized change is a candidate for `tickets`; Vibe Mode must obtain transition approval before recording it.
