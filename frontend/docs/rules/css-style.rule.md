Refactor className string concatenations to use the `classnames` library.

## Task

### Replace every template-literal className that does conditional composition — e.g.:

```jsx
className={`${styles.card} ${urgent ? styles.urgent : ''}`}
```

### Never Use Inline CSS in Components
Do not use inline styles (the style prop/attribute) inside components. All styling must live outside the component markup.

Do:

jsx
// CSS Modules
import styles from "./Button.module.css";

export function Button({ children }) {
  return <button className={styles.button}>{children}</button>;
}
css
/* Button.module.css */
.button {
  padding: 8px 16px;
  background: #0b5fff;
  color: #fff;
}

## React: Never inject CSS via `<style>` or `style={{ }}` in components

**Rule:** Components must not contain styling. No `<style>` tags, no template
literals of CSS, no `style={{ ... }}` for anything that isn't a **runtime-dynamic
value** (see the narrow exception below). Styles live in a stylesheet — CSS
Modules, a plain `.css`/`.scss` file, or the project's Tailwind classes.

```jsx
// ❌ BANNED — inline <style> block with hand-written CSS
function AssigneeRow({ children }) {
  return (
    <>
      <style>{`
        .assignee-actions { opacity: 0; transition: opacity .15s ease; }
        .assignee-row:hover { background: #f9fafb; }
        .assignee-row:hover .assignee-actions { opacity: 1; }
      `}</style>
      <div className="assignee-row">{children}</div>
    </>
  );
}