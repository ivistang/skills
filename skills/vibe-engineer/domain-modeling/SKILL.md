---
name: domain-modeling
description: Build or consume a project's domain model. Use when challenging or recording terminology, writing a glossary or map, updating current architecture, recording or revising an ADR, or choosing which domain owns a fact.
---

# Domain Modeling

Actively build and sharpen the project's domain model as you work. This is the *active* discipline: challenge terms, probe scenarios, write the right layer the moment a term or decision crystallises, and keep the project's current architecture true. For a read-only lookup, use the workflow to locate the material and stop when no document needs changing.

## Workflow

1. **Locate and lazily read the material the task needs.** Done when the task-relevant existing docs have been read without loading unrelated domains.
   - Terminology: read the root glossary map, then the owning domain's glossary. Follow a relationship or another domain's term only when the task needs it.
   - Current architecture: read the root architecture map, then the relevant domain's architecture topic(s).
   - Decision: read the relevant ADR(s) indexed by the architecture map.
   - If no map or domain layout exists yet, use the project's documented layout and adapt; create files lazily when the first content lands. An absent glossary, architecture topic, or ADR directory is silence, not a finding. Do not read both maps, unrelated domains, or all ADRs by default.
2. **Locate the owner.** Done when one domain owns the fact and the others will point to it.
   - Reuse the project's existing domain slugs; do not invent a new domain for a fact that an app/package domain can own. Prefer the specific owning domain over the global `main`; reserve `main` for facts no single domain can own. When several domains consume a fact, pick one authoritative owner and point the others to it.
   - If the owner is genuinely unclear after reading the maps and code, ask rather than guess.
3. **Write the correct layer as the fact lands in the current work.** Done when the fact sits in exactly one layer with the right scope.
   - Glossary: the domain term only, no implementation details — see [reference/GLOSSARY-FORMAT.md](reference/GLOSSARY-FORMAT.md).
   - Architecture: current technical truth, a living document — see [reference/ARCHITECTURE-FORMAT.md](reference/ARCHITECTURE-FORMAT.md).
   - ADR: decision rationale, trade-offs, and evolution only when the decision is hard to reverse, surprising without context, and a real trade-off — see [reference/ADR-FORMAT.md](reference/ADR-FORMAT.md).
   - Split a mixed document into complete topics owned by their domains; do not create micro-docs for a single paragraph or table row. Keep rationale in ADRs and current contracts in architecture, each pointing to the other instead of duplicating.
4. **Update affected maps.** Done when every new, moved, or re-indexed glossary, architecture topic, or ADR is findable from the root maps and its index entry is accurate (glossary context labels match the glossary title; ADR numbering rules are satisfied).
5. **Run the checker.** Done when it exits clean:

   Run from the project home root:

   ```bash
   python3 -I <skill-dir>/scripts/domain_docs_check.py --root .
   ```

   Fix violations in place; the checker never auto-fixes or renames files.

Commits follow the session's authorization; otherwise leave the documentation edits uncommitted.

## During the session

- **Challenge against the glossary.** When the user uses a term that conflicts with the existing glossary, call it out immediately: "Your glossary defines X as A, but you seem to mean B. Which is it?"
- **Sharpen fuzzy language.** Propose a precise canonical term and record the avoided synonyms; distinguish concepts instead of blurring them.
- **Discuss concrete scenarios.** Invent edge-case scenarios that force precision about boundaries between concepts.
- **Cross-reference with code.** Check that the implementation agrees with the stated model; surface contradictions as a question instead of silently choosing a side.
- **Surface conflicts with ADRs explicitly.** Never silently override an existing decision: "_Contradicts ADR-NNNN (decision), but worth reopening because…_"
