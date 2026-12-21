---
name: interview
description: Clarify intent through shallow fact discovery, focused questions, and restatement confirmation. Use when framing a question or change name, confirming a design, or clarifying follow-up feedback.
---

# Interview

Reach conversational consensus on what the user wants before anyone acts on it.

## Loop

1. **Shallow discovery.** Read the relevant code, current specs, active changes, domain docs, and any inventory, map, or context the caller supplied; for follow-up feedback, include the current change and local tickets. Keep this pass conversational and shallow — enough to frame the question and draft a restatement. End when you can frame the question and draft a restatement.

2. **Frame the understanding.** From the context and discovery, name goals, scope, boundaries, constraints, and open questions; mark ambiguity and gaps. End when every goal, scope boundary, constraint, and open question is named.

3. **Ask focused questions.** Ask one round at a time about what is currently blocking understanding. Build the restatement from the user's decisions and confirmations. End when no question blocks the restatement, or the remaining question is named.

4. **Restate and confirm.** Show the user the current understanding and ask whether it is accurate and complete. Revise and repeat until the user confirms. If information is insufficient or the user stops, name the unresolved question explicitly. End when the user confirms the restatement is accurate and complete, or the unresolved question is named.

## Contexts

- **Change framing.** Frame the problem, name the change, and confirm the drafted restatement.
- **Design confirmation.** Present the design as the restatement.
- **Follow-up feedback.** Clarify what behavior should change and what should stay, the scenarios, boundaries, and counterexamples, the acceptance intent and open decisions, and whether this is a defect fix, a contract gap, or new scope.

## Boundaries

- Output is the conversational restatement and open questions only.
- Evidence-grade exploration, research, prototypes, and durable domain updates belong to the owning workflow.
- Confirmation covers the understanding only; disposition, implementation approval, and gate exceptions stay with their owners.
