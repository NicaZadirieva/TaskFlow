This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## API authentication

Set `NEXT_PUBLIC_BACKEND_URL` to the backend API base URL, including `/v1`
(for example, `http://127.0.0.1:8000/v1`). Restart Next.js after changing it;
production deployments also require a rebuild.

Login stores the JWT in an HttpOnly cookie on the frontend host. Browser API
methods use `/api/backend`, which Next.js proxies to the configured backend
with that cookie. This also works when frontend and backend have different
hosts. Server requests use the backend URL directly and must forward cookies
from the incoming request explicitly. Backend 401 and 403 responses pass through
the API proxy without redirects to the login page.

## Task save errors

Task creation and editing keep form values after a failed save and show a persistent
Russian message with a Retry button («Повторить»). Retry validates and submits the
current values; duplicate submissions are blocked while saving. Authentication,
permission, missing task, version conflict, and validation errors have specific
messages. For a version conflict, refresh the page before saving again.

## Project hourly payment settings

Project owners can configure hourly payment below the project task list. Budget
and planned hours are project totals; specialist roles and hourly rates are saved
together in a separate form. Each specialist and role pair must be unique.

When adding a rate, the form shows whether that role already has a project rate
or uses the specialist's default. Owners can copy the default into the form.
Save roles and rates before assigning specialists to tasks with matching roles:
assignment rates are captured at assignment time, and existing assignments are
not recalculated. Without either rate, the assignment's hours have no monetary
cost in budget calculations. The expandable guide also explains restrictions on
changing rates for active assignees after a project has started.

## Tests

The `/tasks` page supports “Доска / Список”. The `view=list` URL parameter
selects the list; the default is the board. Switching views preserves filters,
sorting and pagination. Filters cover priority, status, tags, assignees and
deadlines; sorting supports creation date, due date and priority in both
directions. “Сбросить фильтры” restores defaults while keeping the selected view.
Both views hide BACKLOG tasks for CLIENT users. Page query names are mapped to
the backend's `tag_ids`, `user_ids`, `sort_by` and `sort_order` parameters by
the shared task request serializer.

Task list and task detail routes show accessible loading indicators and skeletons
while server data is pending. Search, filter, sorting, view and pagination changes
reset the list's Suspense boundary. Background polling keeps existing cards visible.
Loading placeholders adapt to narrow screens and respect reduced-motion settings.

Run `npm ci`, then `npm test` to run the API regression tests and UI component
tests. Use `npm run test:ui` for a single UI run or `npm run test:ui:watch` while
editing. No backend, credentials, or browser installation is needed.

UI tests use Vitest, jsdom, React Testing Library, and the real Ant Design
components. Only API request boundaries and Next.js navigation are mocked.
They cover role-specific status labels and filter options, CLIENT restriction
notices and hidden BACKLOG tasks, OWNER assignment validation, submitted task version and refreshed
assignee, and priority indicators for critical, high, medium, and low tasks.
These component tests do not verify backend authorization or tenant isolation.

CLIENT users see “Вы не можете создавать задачи” instead of the task creation
form and on project task pages. Task lists show “Бэклог скрыт” and omit BACKLOG
tasks for CLIENT, including project previews. The status filter omits BACKLOG
for CLIENT; old URLs with that filter still show the explanation. The backend
also excludes BACKLOG from CLIENT reads, returns 404 for direct task access,
and rejects task creation with 403.

## Local development

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.

Password changes are restricted to active OWNER users. The settings page and menu restrict access by role; `PATCH /v1/user/{user_id}/password` accepts `{ "new_password": "..." }` and enforces OWNER access and tenant isolation in the backend. Passwords require at least 6 characters and at most 72 UTF-8 bytes.

TEAM users see task assignees directly in lists and Kanban, with read-only
roles, actual and planned hours, assignment status, and removal reasons. Only OWNER can add,
remove, or restore assignees; the API enforces the same restriction.

For TEAM, unassigned tasks display only 0 without an executor layout. The
read-only list includes every returned assignment, including the current user.

## Task search and pagination

The task search field matches a case-insensitive substring in the title or
description. Press Enter or the search button to apply it; clearing the field
removes the search. Search is saved as `q` in the URL and combines with all
existing filters and sorting. A new search resets the offset to zero.
Pagination uses `limit` and `offset`, preserves the query and selected view,
and counts only matching accessible tasks. Changing the page size starts at
the first page. Both `/v1/task/all` and `/v1/task/my` accept `q`; `%` and `_`
are treated as literal characters.

## Preliminary project estimate

`GET /v1/project` and `GET /v1/project/{id}` return `preliminary_estimate`
as a decimal string. The backend sums each accessible task's executor planned
hours multiplied by its saved hourly rate, including historical assignments.
Missing hours or rates contribute zero; tasks without assignments contribute
zero. Manually entered task budgets and actual hours do not affect this estimate.
Tenant and role visibility apply before aggregation, so TEAM and CLIENT totals
can differ from OWNER totals. Project cards and details display this value as
«Предварительная оценка»; it is not a final invoice.
