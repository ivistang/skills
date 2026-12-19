# Explore stage

Use this reference when `state.md` has `stage: explore`.

1. Pass the current idea or committed change pointer and user decisions to `spec-explore`.
2. Let `spec-explore` own exploration records, design, domain writebacks, validation, and the explore commit. Vibe Mode supplies pointers and records outcomes, not a second exploration procedure.
3. If the question is too foggy for one session, recommend `wayfinder` and exit Vibe Mode without creating effort state. A tracked effort that switches to Wayfinder discards its local state; later re-entry starts from a committed change with explicit user-authorized `init`.
4. Record the resulting exploration/design pointers and pending decisions in `state.md`.

The stage returns when `spec-explore` reports committed exploration and explicit user design consensus, when it recommends Wayfinder, or when a blocker/interruption is recorded. A normal completed result is a candidate for `propose`; Vibe Mode must still obtain transition approval. Explore may re-enter itself or return to `propose` only through the pre-implement transition rules.
