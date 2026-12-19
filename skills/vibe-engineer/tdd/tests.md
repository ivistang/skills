# Good and Bad Tests

## Separate scenario evidence from durable ownership

A scenario may legitimately cross the whole product. Durable tests divide that evidence into state, mechanism, and wiring responsibilities. Do not give every test the scenario's entire infrastructure.

For a scenario such as "open tabs are persisted in browser local storage", use the following shapes.

### Good: state semantics without storage

```typescript
test("closing the active tab activates the previous tab", () => {
  const tabs = createTabStore();
  tabs.open(NOTE_A);
  tabs.open(NOTE_B);

  tabs.close(NOTE_B);

  expect(tabs.state.activeNoteId).toBe(NOTE_A);
});
```

This test owns tab transitions. It does not clear, seed, or inspect local storage. Replacing the persistence mechanism leaves it unchanged.

### Good: persistence owns the storage boundary

```typescript
test("rehydration restores the durable open-tab projection", async () => {
  const storage = memoryStorage();
  await persistTabs({ openNoteIds: [NOTE_A, NOTE_B], activeNoteId: NOTE_B }, storage);

  const restored = await rehydrateTabs(storage);

  expect(restored).toEqual({ openNoteIds: [NOTE_A, NOTE_B], activeNoteId: NOTE_B });
});
```

The adapter may use a memory `Storage`. Add round-trip, partialization, corruption, migration, and storage-failure cases only when those are real contracts. Assert the stored JSON shape only when that shape is itself a compatibility contract.

### Good: scratch evidence preserves the real scenario

```typescript
test("open tabs survive a real page reload", async ({ page }) => {
  await openDocument(page, NOTE_A);
  await openDocument(page, NOTE_B);

  await page.reload();

  await expect(openTabs(page)).toEqual([NOTE_A, NOTE_B]);
  await expect(activeTab(page)).toBe(NOTE_B);
});
```

This belongs in `.scratch/local/tests/` while it is development and PR-review evidence. The merger copies it into the integration worktree's named scratch directory for review. If it also provides unique, economical production-wiring coverage, its reviewed durable counterpart may remain in the appropriate acceptance or composition suite.

### Bad: mechanism leakage into an unrelated UI test

```typescript
test("closing a tab updates the opened list", async () => {
  window.localStorage.setItem("workspace", JSON.stringify({
    open_note_ids: [NOTE_A, NOTE_B],
    active_note_id: NOTE_B,
  }));
  render(<Workspace />);

  await closeTab(NOTE_B);

  expect(openedRows()).toHaveLength(1);
  expect(JSON.parse(window.localStorage.getItem("workspace")!)).toEqual({
    open_note_ids: [NOTE_A],
    active_note_id: NOTE_A,
  });
});
```

The title claims a UI responsibility, but the test also owns storage format and persistence. Arrange ordinary UI state through the public store or UI seam. Leave storage assertions to the adapter and minimal production-wiring tests.

## General durable-test rules

**Use public interfaces.** Code can change entirely while the observable contract stays stable. A good test survives refactors that do not change its owner's behavior.

**Use independent oracles.** Expected values come from a known-good literal, worked example, or spec, not from recomputing the implementation.

```typescript
// BAD: Expected value repeats the implementation.
const expected = items.reduce((sum, item) => sum + item.price, 0);
expect(calculateTotal(items)).toBe(expected);

// GOOD: Independent worked example.
expect(calculateTotal([{ price: 10 }, { price: 5 }])).toBe(15);
```

**Verify through the owning interface.** Do not query a private database or storage side channel to prove an unrelated API contract.

```typescript
// BAD: Bypasses the public interface to inspect persistence.
await createUser({ name: "Alice" });
const row = await db.query("SELECT * FROM users WHERE name = ?", ["Alice"]);
expect(row).toBeDefined();

// GOOD: Verifies the caller-visible outcome.
const user = await createUser({ name: "Alice" });
const retrieved = await getUser(user.id);
expect(retrieved.name).toBe("Alice");
```

**Prefer one focused responsibility over a narrative chain.** Multiple assertions may explain one observable outcome, but assertions about persistence, navigation, rendering, and saving usually signal separate owners. A red test should identify the contract that failed rather than only the product story that stopped halfway.
