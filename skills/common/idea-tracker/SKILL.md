---
name: idea-tracker
description: Idea inbox under notes/idea/. Use when capturing an idea from its template or listing ideas by description to find same-direction ones.
disable-model-invocation: true
---

# Idea tracker

`notes/idea/` is an inbox for improvement directions nobody has committed to, and its goal is to be empty: an idea leaves once a human adopts or rejects it. An idea stands on its own content, because the candidate registry and `progress/` that produced it are pruned.

## Template

<idea-template>
---
description: <!-- one line, short enough to scan in a listing: what would change and what problem it solves -->
---

# <!-- title -->

<!-- background, conclusions so far, open questions -->
</idea-template>

File it as `notes/idea/YYYY-MM-DD-<slug>.md`: the registration date and an English kebab-case slug.

## Capture

List the inbox. An idea pointing the same way as an existing one goes into that note; otherwise create a note from the template. End when the note reads on its own and the listing shows its description.

```bash
grep -H '^description:' notes/idea/*.md | sed 's|^notes/idea/||; s|\.md:description:|  |' | sort   # every idea and its description
grep -L '^description:' notes/idea/*.md                                                    # ideas missing a description
```
