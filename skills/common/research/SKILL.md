---
name: research
description: "Investigate a focused question against high-trust primary sources and capture the findings as a single cited Markdown note. Use when a topic, documentation fact, API behavior, or reading legwork must be researched."
---

Investigate one focused question against **primary sources** and capture the findings in one Markdown file. Use a background agent when the reading is long-scheduled or can proceed while the caller works; otherwise investigate directly.

## Process

1. **Fix the question and destination.** State the question, what decision it unblocks, and the source scope. Use the destination path the caller gave; otherwise match where the repo already keeps such notes, or choose a sensible path and say where.
2. **Use primary sources.** Prefer official docs, source code, specifications, and first-party APIs over secondary write-ups. Record the exact source pointer, version or revision, and access date. Follow each claim back to the source that owns it.
3. **Separate fact, inference, and unknowns.** Cite every factual claim to its source. Label inferences and guesses; state what would settle each unknown and what was not checked.
4. **Write one note.** Preserve existing headings, frontmatter, or template when the destination already exists. Do not edit product code, specs, or other repository files; do not commit unless the caller asks.
5. **Report the result.** Return the path, the concise answer, and the unresolved unknowns. If a source is unavailable, say so instead of guessing.

## Guardrails

- Prefer primary evidence over summaries; never invent links, quotes, version numbers, or observed behavior.
- Keep findings in one file so the caller can review and cite one artifact.
- Do not turn investigation into implementation; fixes and artifact edits belong to the caller's workflow.
