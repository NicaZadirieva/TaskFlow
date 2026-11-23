## Deprecated Constructions

**Never use deprecated constructions.**

- Do not introduce, preserve, or copy deprecated APIs, props, options, language features, configuration keys, or patterns.
- Before using a library/framework API, check the current documentation and TypeScript declarations. If it is marked `@deprecated`, do not use it.
- When you encounter a deprecation warning, migrate to the documented replacement instead of suppressing it.
- Do not hide deprecation warnings with `@ts-ignore`, `@ts-expect-error`, `eslint-disable`, type casts, or comments unless explicitly approved.
- Prefer current stable APIs and documented migration patterns.
- If no documented replacement exists, stop and ask for clarification rather than guessing.
- Treat newly introduced deprecation warnings as blocking issues in code review.

Example — Ant Design v6 `Select`:

````tsx
// ❌ Deprecated
<Select
  showSearch
  optionFilterProp="label"
  filterOption={filterFn}
/>

// ✅ Current
<Select
  showSearch={{
    optionFilterProp: 'label',
    filterOption: filterFn,
  }}
/>

Example - Ant Design v6 Listy instead of List:

```tsx
// ❌ Deprecated
<List
  dataSource={items}
  renderItem={(item) => <List.Item>{item.content}</List.Item>}
  rowKey="id"
/>

```tsx
// ✅ Current
<Listy
  items={items}
  itemRender={(item) => item.content}
  rowKey="id"
  height={400} // height is required for virtual scrolling
/>

## Readability: No Complex Constructions

**Do not write complex constructions. Divide them into simple, readable functions.**

Complexity hides bugs and makes code review harder. When a piece of logic has more
than one branch, extract it into a named function with early returns.

### Rules

- **No nested ternaries.** A ternary may contain at most one condition. If you need
  two or more, extract a function with `if`/`return`.
- **No multi-level ternaries inside JSX.** JSX must stay declarative. Move all
  conditional rendering logic into a named helper function or a small component.
- **Prefer early returns over `else`.** Flat `if (...) return ...;` sequences read
  top-to-bottom and eliminate indentation pyramids.
- **Name the function after the question it answers**, not after the mechanism:
  `getHourlyRateText`, not `formatRate`.
- **Keep functions pure when possible.** Pass dependencies as arguments instead of
  closing over component state, so the function is testable in isolation.
- **One function, one job.** If a helper needs a comment explaining a branch, split it.
- **Extract to a component when the output is purely presentational** and reused, or
  when it bundles a label with a value.
- **Divide widgets into entities and features especially when widget has 120 and more code rows**
- **Don't mix hooks with components**
- **Одна папка внутри features/entities/widgets - один компонент с кодом в index.tsx**

### Example — forbidden

```tsx
<Typography.Paragraph>
  Почасовая ставка:{' '}
  {rates.isError
    ? 'не удалось загрузить'
    : rates.isFetching
      ? 'загрузка…'
      : rate == null
        ? 'не задана'
        : `${rate} ₽/ч`}
</Typography.Paragraph>

## React: No Synchronous setState in useEffect

**Rule:** Never call `setState` synchronously inside a `useEffect` to reset or
derive state in response to prop changes. This triggers cascading renders and
is flagged by `react-hooks/set-state-in-effect`.

```jsx
// ❌ BANNED — synchronous setState in effect
useEffect(() => {
  if (open && assignee) {
    setHours(0);
    setMinutes(0);
    setComment('');
  }
}, [open, assignee]);
````

## React: Handle React Compiler "incompatible library" skips

**Rule:** Treat `Compilation Skipped: Use of incompatible library` as a
**known, expected** outcome — not an error — but resolve it deliberately.
Never leave a raw incompatible-API call unguarded, and never pass an
incompatible API's return value (the function or the mutable object) into a
memoized child.

React Compiler skips optimizing a component/hook that calls such an API so it
cannot emit stale UI. The skip itself is safe; the danger is passing those
values across a memoization boundary.

```jsx
// ❌ BANNED — incompatible function passed down to a memoized child
function Form() {
	const { watch } = useForm();
	const email = watch('email'); // interior-mutable function
	return <MemoizedField value={email} />; // stale UI risk
}

// ✅ useWatch is the compiler-safe replacement for watch()
const { control } = useForm();
const email = useWatch({ control, name: 'email' });
```
