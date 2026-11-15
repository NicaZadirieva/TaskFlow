Organize each API request under a domain-specific folder with `server` and `client` subfolders. Server requests are for Server Components only; client requests can be imported by Client Components and must not depend on server-only APIs. Place the shared mock request in the common domain-specific folder alongside `server` and `client`, and select it using the existing mock-mode convention.

## When generating or refactoring API client code, follow this rule strictly:

Never overload a single function to handle both collection and item endpoints. Each distinct API route must have its own dedicated function. Never save several functions with requests at one file - divide them to files.

### Core rule

GET /product (collection) and GET /product/{id} (single item) are different endpoints and must be different functions.

The same applies to any parameterized vs. non-parameterized route pair, e.g.:

GET /users vs. GET /users/{id}

POST /orders vs. POST /orders/{orderId}/cancel

DELETE /comment vs. DELETE /comment/{commentId}

Do not implement optional-parameter branching like if (id) { ... } else { ... } inside one function.

Do not use overloaded signatures, default null/undefined IDs, or route-string concatenation to collapse two endpoints into one.

Examples:
// ✅ Correct — separate functions per endpoint
export function getProducts(): Promise<Product[]> { /* GET /product _/ }
export function getProductById(id: string): Promise<Product> { /_ GET /product/{id} */ }

// ❌ Incorrect — one function for both
export function getProduct(id?: string): Promise<Product | Product[]> { ... }

## React: No `fetch` (or any HTTP call) inside components

**Rule:** Components must never call `fetch`, `axios`, `XMLHttpRequest`,
`$.ajax`, or any other network primitive directly — not in render, not in
handlers, not in effects. All HTTP access goes through a **custom hook** or a
**service module**. Components only call that function/hook and consume its
result.

```jsx
// ❌ BANNED — fetch inside a component
function UserCard({ id }) {
  const [user, setUser] = useState(null);

  useEffect(() => {
    fetch(`/api/users/${id}`)
      .then((r) => r.json())
      .then(setUser);
  }, [id]);

  return <div>{user?.name}</div>;
}