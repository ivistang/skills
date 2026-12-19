# Tickets stage

Use this reference when `state.md` has `stage: tickets`.

1. Pass the formalized change or other approved source to `to-tickets`. The skill owns vertical slicing, blocking edges, the provider-neutral ticket plan, and user approval of the breakdown; `issue-tracker` owns the label and logical graph rules.
2. After the plan is approved, read `workflow/vibe/TICKETS.md` when it exists and follow its repository publication instructions. Without that file, use the repository's already configured issue-tracker adapter. Vibe Mode does not prescribe a provider command.
3. Record the coordination ticket, implementation ticket pointers, verified graph, and any publication recovery state.

The stage completes only when the repository's publication adapter reports a verified coordination ticket and implementation graph with real stable IDs. That result is a candidate for `implement`; Vibe Mode must obtain explicit approval before starting implementation. A breakdown problem may return to `propose` under the pre-implement rules.
