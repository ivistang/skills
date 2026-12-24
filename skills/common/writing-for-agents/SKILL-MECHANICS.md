# Skill mechanics

The skill-specific branch of [`writing-for-agents`](SKILL.md): what changes when the document is a skill (frontmatter, invocation, calling other skills, instruction style, and router skills). Everything else about writing it is the universal reference in `SKILL.md`.

## Invocation

Two choices, trading the two loads:

- A **model-invoked** skill keeps a `description`, so the agent can fire it autonomously, and other skills can reach it. You can still type its name: model-invocation always _includes_ user reach; a description only ever adds agent discovery, never removes the human's. The description is the skill's top-level context pointer, forced to stay loaded at all times: permanent context load in exchange for discoverability. A model-invoked skill whose content is all reference is also one home for shared reference: another skill can invoke it, so reference needed by several skills lives in one place. Mechanics: omit `disable-model-invocation`, and write a model-facing description carrying the trigger branches (the pointer-writing rules in `SKILL.md` apply in full).
- A **user-invoked** skill strips the description from the agent's reach: only the human typing its name can invoke it, and no other skill can. Zero context load, but it spends cognitive load: you are the index that must remember it exists. Mechanics: set `disable-model-invocation: true`; the `description` becomes human-facing: a one-line summary, trigger lists stripped.

Pick model-invocation only when the agent must reach the skill on its own, or another skill must. If it only ever fires by hand, make it user-invoked and pay no context load.

Shared reference that two user-invoked skills both need can live in neither: with no descriptions, neither can fire the other. Push it to a plain file outside the skill system: external reference any skill can point at.

## Calling other skills

Describe the work and its completion criterion, then load the skill directly: `Load the ticket-tracker skill` — not a wrapped call like `call the ticket-tracker skill to append a comment`. The loaded skill supplies the commands and method. Once a skill is loaded, later steps do not repeat its routing (`ticket operations go through ticket-tracker`): the loaded skill's instructions are the single source for how its operations run.

Reference other skills at the interface level — the script, command, or data file you act on (e.g. `vibe_state.py lesson-add`, the effort's `state.md`) — never their documentation; relative routes break when skill directories move, and same-directory links may stay relative.

## Instruction style

- **State the action, not ownership.** Name the actor only where a step needs it (`The coordinator records...`); drop ownership and authority labels (`owns...`, `is the reviewer's responsibility`, `has authority to...`) that add no behavior. Where authority is a real boundary, state the allowed or forbidden action instead.
- **One term, one meaning.** Define each coined term at first use and reuse the same word everywhere; drifting synonyms read as different things.
- **Unambiguous instructions.** Each instruction names the exact action, its inputs, and a checkable completion criterion. Replace vague qualifiers (`appropriately`, `as needed`, `relevant`) and ambiguous referents (`it`, `the current one`) with the concrete object or rule.

## Splitting by invocation

The invocation cut of splitting (the sequence cut lives in `SKILL.md`): split off a model-invoked skill when you have a distinct leading word that should trigger it on its own (a trigger word you actually use in your prompts), or another skill must reach it. You pay context load for the new always-loaded description, so that independent reach has to be worth it.

## Router skills

When user-invoked skills multiply past what you can remember, that piled-up cognitive load is cured by a **router skill**: one user-invoked skill that names the others and when to reach for each, so the human has one skill to remember instead of many. It can only hint, never fire them: user-invoked skills have no description, so nothing but the human can reach them.
