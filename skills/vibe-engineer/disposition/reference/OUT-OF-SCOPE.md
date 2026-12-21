# Out-of-Scope Knowledge Base

The project-home `out-of-scope/` directory stores persistent records of rejected feature requests. It lives in the project home, not in a code repository. It serves two purposes:

1. **Institutional memory**: why a feature was rejected, so the reasoning is not lost when the issue is closed
2. **Deduplication**: when a new issue matches a prior rejection, the skill surfaces the previous decision instead of re-litigating it

Rejected enhancement candidates from a delivery's `disposition` land in this same `out-of-scope/` directory; issue triage reads these records during gather context alongside records derived from issues.

## Directory structure

```
out-of-scope/
├── dark-mode.md
├── plugin-system.md
└── graphql-api.md
```

One file per **concept**, not per issue. Multiple issues requesting the same thing are grouped under one file.

## File format

Write the file in a relaxed, readable style, more like a short design document than a database entry. Use paragraphs, code samples, and examples to make the reasoning clear and useful to someone encountering it for the first time.

```markdown
# Dark Mode

This project does not support dark mode or user-facing theming.

## Why this is out of scope

The rendering pipeline assumes a single color palette defined in
`ThemeConfig`. Supporting multiple themes would require:

- A theme context provider wrapping the entire component tree
- Per-component theme-aware style resolution
- A persistence layer for user theme preferences

This is a significant architectural change that doesn't align with the
project's focus on content authoring. Theming is a concern for downstream
consumers who embed or redistribute the output.

```ts
// The current ThemeConfig interface is not designed for runtime switching:
interface ThemeConfig {
  colors: ColorPalette; // single palette, resolved at build time
  fonts: FontStack;
}
```

## Prior requests

- #42: "Add dark mode support"
- #87: "Night theme for accessibility"
- #134: "Dark theme option"
```

### Naming the file

Use a short, descriptive kebab-case name for the concept: `dark-mode.md`, `plugin-system.md`, `graphql-api.md`. The name should be recognizable enough that someone browsing the directory understands what was rejected without opening the file.

### Writing the reason

The reason should be substantive: not "we don't want this" but why. Good reasons reference:

- Project scope or philosophy ("This project focuses on X; theming is a downstream concern")
- Technical constraints ("Supporting this would require Y, which conflicts with our Z architecture")
- Strategic decisions ("We chose to use A instead of B because...")

The reason should be durable. Avoid temporary circumstances ("we're too busy right now"); those are deferrals, not rejections.

## When to check `out-of-scope/`

During issue triage (Step 1: Gather context), read all files in project-home `out-of-scope/`. When evaluating a new issue:

- Check if the request matches an existing out-of-scope concept
- Match by concept similarity, not keyword: "night theme" matches `dark-mode.md`
- If there is a match, state the prior decision and its reasoning in the triage comment without citing the local file path; the maintainer decides whether to confirm, reconsider, or treat the request as distinct.

## When to write to `out-of-scope/`

Only when an **enhancement** (not a bug) is *rejected* as `wontfix`. Rejected enhancement candidates from a delivery are recorded by `disposition`; a rejected issue direction is recorded by the maintainer.

When something is closed as `wontfix` because it is **already implemented**, the closing comment points to where the feature already lives. That is a built feature, not a rejected one; recording it would poison the dedup checks with false rejections.

The record flow:

1. Confirm the feature request is rejected as out of scope
2. Check if a matching `out-of-scope/` file already exists
3. If yes: append the request to the "Prior requests" list
4. If no: create a new file with the concept name, decision, reason, and first prior request

## Updating or removing out-of-scope files

When the maintainer changes their mind about a previously rejected concept:

- Delete or update the out-of-scope file
- Old issues stay closed as historical records
- The new issue that triggered the reconsideration proceeds through normal triage
