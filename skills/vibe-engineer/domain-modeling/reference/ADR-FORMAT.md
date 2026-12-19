# ADR Format

ADRs live in `domains/<slug>/adr/` (adapt the project's documented layout) and use sequential, globally unique numbering: `NNNN-slug.md`.

## When to offer an ADR

All three must be true:

1. **Hard to reverse**: the cost of changing your mind later is meaningful.
2. **Surprising without context**: a future reader will look at the code and wonder why on earth it is this way.
3. **The result of a real trade-off**: genuine alternatives existed and one was chosen for specific reasons.

If any is missing, skip the ADR. Do not turn every code fact or reversible choice into an ADR.

## Numbering

Numbering is global across **all** domains' `adr/` directories: scan every `domains/*/adr/*.md`, take the highest four-digit number, and add one. Do not number per domain.

- A duplicate four-digit number is a violation; the checker must fail and report it.
- Gaps in the historical sequence are not failures and do not require backfilling.
- Historical filenames are stable and immutable. Recorded duplicate corrections are the explicit exception, documented in the architecture map; do not silently rename other files.
- New ADRs take the next global number; update the architecture map index (number, title, owning domain, path) and the stated next number.

## Template

```md
# {Short title of the decision}

{1-3 sentences: what's the context, what did we decide, and why.}
```

An ADR can be a single paragraph. The value is recording *that* a decision was made and *why*, not filling out sections.

## Optional sections

Include only when they add genuine value; most ADRs will not need them.

- **Status** frontmatter (`proposed | accepted | deprecated | superseded by ADR-NNNN`): useful when decisions are revisited.
- **Considered Options**: only when rejected alternatives are worth remembering.
- **Consequences**: only when non-obvious downstream effects need calling out.

## Lifecycle and current pointers

- ADRs are append-only as decision history: do not rewrite the historical decision narrative. A later decision supersedes or revises a prior one through its status/revision pointer and a link, rather than editing the old decision away.
- Only update pointers when paths move or a link is broken, and link the current architecture authority; current behavior belongs in architecture, not copied into a new ADR.
- When a decision is revisited, add the new ADR (or status change where the project supports it) and link both directions.
