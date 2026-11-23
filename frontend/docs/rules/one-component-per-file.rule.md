## ONE COMPONENT PER FILE

- Each file contains exactly one component.
- Each component in `features`, `entities`, or `widgets` has its own folder,
  with the component code in `index.tsx`.
- Do not co-locate a second component, subcomponent, helper component,
  or demo component in the same file.
- Subcomponents go in their own component folders with `index.tsx` and are
  imported explicitly.
- Tests for a component live in a separate test file.
