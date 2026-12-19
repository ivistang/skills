# Architecture Format

## Files

Current architecture lives per domain at `domains/<slug>/architecture/<topic>.md` (adapt the project's documented layout). Architecture is a **living document** describing what is true now — not history and not a decision log.

- Create a topic only when the domain has a substantive current contract. Do not create a file solely for symmetry, a one-line responsibility, or each paragraph or table row of a mixed source document.
- Split a mixed document along complete topics/owners and merge same-owner, same-topic content. A single sentence of app/package responsibility belongs in the architecture map's domain entry, not its own file.
- Keep the global layer thin: a global `main` domain holds only truly global contracts (for example system topology and cross-domain dependency discipline). Product scope and stage boundaries belong in product/roadmap docs; repository/tooling operations belong in existing development docs.
- For a mixed source, distribute facts to the owning topics; do not generate one "authority" / "overview" micro-doc per slug. Put operational runbooks in the project's development docs and point them to the single architecture authority instead of duplicating the contract.

## Ownership and pointers

- One authoritative write source per fact. A current contract lives only in its owning domain's architecture; other domains, glossaries, and ADRs point to it.
- When several domains consume the same fact, choose one owner and add pointers in the consumers. Do not copy the same contract into each domain.
- Architecture states the current decision outcome and constraints; the decision's rationale, alternatives, and evolution belong in an ADR. Link between them instead of duplicating.
- A topic's header should identify its owning domain and link to related topics and the relevant ADR(s). Keep relative Markdown links resolvable.

## Architecture map

The root map is `domains/architecture-map.md` and is the cross-domain navigation:

- Lists every domain with a one-sentence responsibility.
- Lists each domain's architecture topics with links, or states that the domain has no independent architecture file.
- Indexes every ADR by number, title, owning domain, and path.
- Records the global ADR numbering rule and the next number; see [ADR-FORMAT.md](ADR-FORMAT.md).

Every architecture file and every ADR under `domains/` must be indexed from `domains/architecture-map.md`; the checker enforces coverage. Do not use the map to duplicate contracts — it is navigation only.
