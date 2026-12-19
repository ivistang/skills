# Glossary Format

## Files and maps

Each domain's glossary lives at `domains/<slug>/glossary.md` (adapt the project's documented layout). Only create a glossary when the domain has at least one independent term; a domain without independent terms is recorded as such in the root glossary map instead of receiving an empty glossary file.

The root map `domains/glossary-map.md` lists the terminology contexts and their relationships:

```md
# Glossary Map

## Contexts

- [Ordering](./ordering/glossary.md): receives and tracks customer orders
- [Billing](./billing/glossary.md): generates invoices and processes payments

## Domains without independent terms

- `shared-ui`: no independent terms; uses the owning domains' definitions.

## Relationships

- **Ordering → Fulfillment**: Ordering emits `OrderPlaced` events; Fulfillment consumes them to start picking
- **Fulfillment → Billing**: Fulfillment emits `ShipmentDispatched` events; Billing consumes them to generate invoices
```

Rules:

- A context entry's link label must equal the linked glossary's H1 title exactly; the checker enforces this.
- A concept is defined once, in its owning domain's glossary. Other domains reference the term and point to the owner instead of creating near-synonyms or duplicate definitions.
- Relationships describe cross-domain direction and contract in one place, not a second definition of each term.
- An absent map or glossary layer is silence until the first term or relationship needs recording.

## Glossary document

```md
# {Domain Name}

{One or two sentence description of what this domain is and why it exists.}

## Language

**Order**:
{A one or two sentence description of the term}
_Avoid_: Purchase, transaction

**Invoice**:
A request for payment sent to a customer after delivery.
_Avoid_: Bill, payment request
```

Rules:

- **Be opinionated.** When several words exist for the same concept, pick the best canonical one and list the others under `_Avoid_`.
- **Keep definitions tight.** One or two sentences. Define what it IS, not what it does or how it is implemented.
- **Domain terms only.** General programming concepts (timeouts, error types, utility patterns) do not belong even if the project uses them heavily.
- **No implementation or contract details.** Behavior, formats, schemas, and workflows belong in architecture; the glossary holds definitions, not specs or scratch notes.
- **Group under subheadings** when natural clusters emerge; a flat list is fine for a small cohesive area.
