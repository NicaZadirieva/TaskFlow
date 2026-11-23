Place components that are not route pages in the `components` folder. Organize them using the existing feature-sliced design structure (such as domain `entities`, `features`, and `widgets`), and keep route files focused on page composition.

Each folder directly inside `entities`, `features`, or `widgets` represents one
component. Put its component code in `index.tsx`. Give additional components
their own folders in the appropriate layer; keep component styles and types
alongside its `index.tsx`.

## Component dependencies

- `widgets` may import components only from `entities`.
- `entities` may import components only from `features`.
- `features` must not import components from `entities` or `widgets`.
  They may compose other features.
- Components may use `shared`, API requests, domain types, utilities, and hooks
  outside `components`. Keep each component's own styles and types with it.
- Import components directly from their folders. Do not use domain barrels
  inside these layers, because barrels can hide the imported component's layer.
- Pass composed content through props such as `children` when components from
  the same entity layer need to appear together.

ESLint enforces these boundaries with `architecture/component-layer-imports`.
