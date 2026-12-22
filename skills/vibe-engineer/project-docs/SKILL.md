---
name: project-docs
description: Find and read project-home docs indexed in QMD (specs, domains, kb, lessons, research, ideas) and add notes under notes/. Use when answering project questions from existing docs, checking business knowledge or prior rulings, looking up development lessons, or recording an idea or research note.
---

# Project docs

Search project-home knowledge before answering from memory or scanning the whole tree. Run `qmd` from the project home root (or any descendant): the project-local `.qmd/` index lives there.

## Where each fact lives

| QMD collection | Directory | Content and authority |
|---|---|---|
| `specs` | `specs/` | Delivered capability requirements. Authoritative for delivered behavior. |
| `domains` | `domains/` | Glossaries, architecture topics, ADRs. Authoritative current consensus; for curated domain navigation read `domains/glossary-map.md` or `domains/architecture-map.md` directly, or load `domain-modeling`. |
| `kb` | `runbook/kb/` | Project knowledge base: business knowledge, or domain knowledge from research that has not landed in this codebase (so it does not live in `domains/`). Verify against current code before applying it to code changes. |
| `lessons` | `runbook/lessons/` | Lessons from actual development on this project: pitfalls, debugging findings, and hard-won experience (free-form English notes). Consult before repeating similar work. |
| `research` | `notes/research/` | Dated research notes. Non-authoritative and point-in-time: check the date and follow primary-source citations before relying on claims. |
| `idea` | `notes/idea/` | Uncommitted idea inbox. **Never treat an idea as an approved requirement, roadmap commitment, or design decision.** |

Not indexed by QMD; read directly when needed:

- `out-of-scope/*.md`: prior `wontfix` rulings. Search with `rg` (or read matching files) before proposing scope that may already have been rejected.
- `PROJECT_MAP.md` and `AGENTS.md`: artifact layout and operating rules.
- `changes/` and `progress/`: active and archived change artifacts and local process records; search with `rg` or read specific files.

## Query and retrieve

1. **Exact terms, names, or titles** — use BM25 (`-c` narrows to a collection; repeat `-c` or omit to search wider):

   ```bash
   qmd search "<terms>" -c specs -n 10
   qmd search "<terms>" -c lessons -c kb -n 10
   ```

2. **Conceptual or differently worded questions** — load the `qmd` skill and write a structured `qmd query` with your own `intent:` plus `lex:`/`vec:` fields and `-c` collection filters.

3. **Fetch source before concluding.** Do not answer from snippets alone. Fetch hits with `qmd get "#<docid>"` / `qmd multi-get` or `qmd get "#<docid>:<line>:<count>"`, or use `--full-path` on search/get results to hand real file paths to `Read`. Cite file paths (and ADR/spec IDs) in answers.

4. **Snapshot caveat.** The QMD index can lag recent edits (`qmd status` shows last-updated age). When you know a file's path or need just-written content, read it directly with `Read`. After **editing or creating** files under an indexed directory (e.g. an idea note, or a runbook lesson during vibe-mode `retro`), run `qmd update` from the project home root so later searches see it; run `qmd embed -c <collection>` to refresh vector embeddings when semantic recall over new entries matters.

## Naming notes

Markdown files under `notes/` (such as `notes/idea/` or `notes/research/`) carry a date prefix `YYYY-MM-DD-<slug>.md` with an English kebab-case slug. Documents outside `notes/` do not use a date prefix. Notes need no `description:` frontmatter or listing index — QMD searches their content. Before recording an idea, search `-c idea` for an existing same-direction note.

## Boundaries

This skill writes only under `notes/` (plus the post-edit `qmd update` refresh). Do not edit `specs/`, `domains/`, `runbook/`, or `out-of-scope/` here: domain model writebacks belong to `domain-modeling`, spec changes belong to `spec-change`, and durable runbook lessons follow `vibe-mode/reference/LESSONS.md` (normally persisted during vibe-mode `retro` with explicit user approval).
