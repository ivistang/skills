---
name: project-docs
description: Find and read project-home docs indexed in QMD (specs, domains, kb, lessons, research, ideas) and capture or deduplicate idea notes. Use when answering project questions from existing docs, checking prior rulings, design decisions, or failure lessons, finding operational knowledge, or recording an idea in notes/idea/.
---

# Project docs

Search project-home knowledge before answering from memory or scanning the whole tree. Run `qmd` from the project home root (or any descendant): the project-local `.qmd/` index lives there.

## Where each fact lives

| QMD collection | Directory | Content and authority |
|---|---|---|
| `specs` | `specs/` | Delivered capability requirements. Authoritative for delivered behavior. |
| `domains` | `domains/` | Glossaries, architecture topics, ADRs. Authoritative current consensus; for curated domain navigation read `domains/glossary-map.md` or `domains/architecture-map.md` directly, or load `domain-modeling`. |
| `kb` | `runbook/kb/` | Runbook knowledge-base entries. Operational guidance; verify against current scripts and config before running. |
| `lessons` | `runbook/lessons/` | Durable failure-class lessons (`## Check` / `## Action`). Consult before repeating risky steps or reviewing recurring defects; verify paths and commands against current code. |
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

## Capture or deduplicate an idea

`notes/idea/` is an inbox for improvement directions nobody has committed to, and its goal is to be empty: an idea leaves once a human adopts or rejects it. An idea stands on its own content, because candidate registries and `progress/` are pruned; never put candidate IDs or source-tracking pointers inside an idea note.

1. Search for same-direction ideas first with `qmd search "<keywords>" -c idea` (or `qmd query` for conceptual overlap). Merge a new thought into an existing note when it points the same way; otherwise create a new file.
2. File a new idea as `notes/idea/YYYY-MM-DD-<slug>.md` using the registration date and an English kebab-case slug, from this template:

   <idea-template>
   ---
   description: <!-- one line, short enough to scan in a listing: what would change and what problem it solves -->
   ---

   # <!-- title -->

   <!-- background, conclusions so far, open questions -->
   </idea-template>

3. Run `qmd update` after creating or updating idea notes so the `idea` collection stays current.

For a quick exact listing of every idea and its one-line summary:

```bash
grep -H '^description:' notes/idea/*.md | sed 's|^notes/idea/||; s|\.md:description:|  |' | sort
grep -L '^description:' notes/idea/*.md
```

## Boundaries

This skill edits only `notes/idea/*.md` (plus the post-edit `qmd update` refresh). Do not edit `specs/`, `domains/`, `runbook/`, or `out-of-scope/` here: domain model writebacks belong to `domain-modeling`, spec changes belong to `spec-change`, and durable runbook lessons follow `vibe-mode/reference/LESSONS.md` (normally persisted during vibe-mode `retro` with explicit user approval).
