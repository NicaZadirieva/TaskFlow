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

After login, the current-user API determines the landing page: OWNER opens Home
(`/`); CLIENT opens `/projects` (the backend limits clients to their own projects); TEAM opens
`/tasks?user=<current-user-id>` with the assignee filter set to their own tasks.
Authentication or current-user lookup failures show an error without navigation.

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
roles, actual and planned hours, assignment status, and removal reasons. OWNER and active task
assignees can change the task status directly in the task header and in TaskRow and
TaskInKanban cards, including returning to OPEN.
Only OWNER can add,
remove, or restore assignees; the API enforces the same restriction.

For TEAM, unassigned tasks display only 0 without an executor layout. The
read-only list includes every returned assignment, including the current user.

## Task search and pagination

The project page also provides CSV and Excel exports of the complete logged
assignment history for its accessible tasks, independent of task pagination.
Each event contains the task, assignee, historical role, actor, timestamp, and
removal or reassignment reason. Excel timestamps use native date cells in Moscow
time, with column filters for sorting and excluding dates or date ranges.

Both task views provide «Экспорт CSV» and «Экспорт Excel». The frontend downloads
files generated by `GET /v1/task/export?format=csv|excel`, passing the same search,
filters, sorting, assignee filters, limit and offset as the list. The backend
reads the current database state with the same tenant and role access checks as
`/v1/task/all`; only the selected page is exported. Empty lists disable export;
request failures display an error. Export requires a backend in mock mode.
Columns: ID, title, description, status, priority, deadline (ISO 8601), active
assignees and tags. Only OWNER exports include «Неудачная оценка»
(«Да»/«Нет» from `estimation_failed`). Only OWNER can view or change this flag;
TEAM and CLIENT receive neither the flag nor its history events from the API.
CSV uses UTF-8 with BOM, semicolon separators and formula protection. Excel
files use `.xlsx` with explicit text cells to keep task content literal.

The task search field matches a case-insensitive substring in the title or
description. Press Enter or the search button to apply it; clearing the field
removes the search. Search is saved as `q` in the URL and combines with all
existing filters and sorting. A new search resets the offset to zero.
Pagination uses `limit` and `offset`, preserves the query and selected view,
and counts only matching accessible tasks. Changing the page size starts at
the first page. Both `/v1/task/all` and `/v1/task/my` accept `q`; `%` and `_`
are treated as literal characters.

## Automatic task estimate fitting

Owners can use «Подобрать исполнителей под план» in both task creation and
editing, including the creation dialog inside a project. Set the reference
planned hours and budget, preview the suggested assignments, then apply and
save the task. Changing the form targets or assignments invalidates the preview.

`POST /v1/task/fit-estimate` is a read-only preview. It accepts `project_id`,
optional `task_id` and `version`, `estimated_hours`, `estimated_budget`, and
`draft_executors` (`user_id`, `role_in_task`, `planned`). Saved assignments are
loaded on the backend, including historical assignments; their hours, plans,
and saved rates are never replaced. Draft assignments also keep their hours.

Candidates are active OWNER/TEAM users in the same tenant, matching the manual
assignment permissions. The project has no separate membership roster. Project
role rates take precedence; users without project rates use their default rate
and the `executor` role. Users without a rate and already assigned users are
excluded. No other tenant's users or projects can participate.

The preview considers single new assignees and pairs of distinct users, fills
remaining hours at 0.01-hour precision, and minimizes the budget difference
within those choices. It returns `additions`, totals, signed deviations and
`exact`. It reports a non-exact result when fixed hours exceed the target,
there are no eligible candidates, or the budget cannot be matched. An exact
match using three or more new assignees is not searched.

New-task assignments use the existing creation payload. Task updates accept
`new_executors`, append them atomically and record assignment history, while
preserving existing assignments. Repeated or historical user IDs fail with 409;
stale task versions also fail with 409. Rates are resolved again on save using
the existing server-side rate rules.

## Preliminary project estimate

`GET /v1/project` and `GET /v1/project/{id}` return `preliminary_estimate`
as a decimal string. The backend sums each accessible task's executor planned
hours multiplied by its saved hourly rate, including historical assignments.
Missing hours or rates contribute zero; tasks without assignments contribute
zero. Manually entered task budgets and actual hours do not affect this estimate.
Tenant and role visibility apply before aggregation, so TEAM and CLIENT totals
can differ from OWNER totals. Project cards and details display this value as
«Предварительная оценка»; it is not a final invoice.

Автоподбор в создании и редактировании задачи позволяет добавлять строки «роль — количество». Роли должны совпадать со ставками проекта (для общей ставки — `executor`). Количество относится к новым назначениям; сохранённые исполнители и часы не меняются. Без строк сохраняется подбор одного или двух исполнителей.

## Frontend entities

Fields in `entities/` use camelCase (for example, `dueDate`, `userId`,
`isActive`, and `hourlyRate`). Backend DTOs retain snake_case. Convert DTOs
with the API mappers before using them as entities, and map entity fields back
to snake_case when building request payloads. The shared client and server user
requests return mapped user entities.

## Offline mode

The open application keeps visited task lists (separately for each filter/page)
and task comments/history in the React Query memory cache until the authenticated
layout is closed or reloaded. Changing tenant, user or role remounts the provider
and starts an empty cache. Data and credentials are not persisted to browser storage.
While offline, the «Нет сети» banner explains that cached data can be stale.
Reconnecting refreshes active task lists and comments/history automatically;
inactive cached queries refresh when used. Failed refreshes retain cached data.
Comment drafts remain editable, but sending requires connectivity; writes are not
queued or automatically replayed. Server rendering, full reloads and uncached
routes still require a connection. This is an offline reading mode for an already
opened application, not an installable PWA.

Черновики полей форм создания и редактирования задач сохраняются в localStorage
при каждом изменении и восстанавливаются при повторном открытии. Они разделены
по организации, пользователю, роли и задаче (для создания — также по проекту).
Срок хранения — 7 дней. Успешное сохранение удаляет черновик, отмена оставляет его.
Новая серверная версия задачи получает отдельный черновик. Список исполнителей
и локальные файлы не сохраняются. При запрете localStorage ручное сохранение доступно.

### Qualification in fit-estimate

Apply the backend migration before starting the application. Enable with
`FIT_ESTIMATE_QUALIFICATION_ENABLED=true` in `backend/.env` and restart the backend
(default false). Clients have no qualification level; client forms and lists hide it,
and creating or updating a CLIENT clears it on the server. Owners set `qualifications`
via user create/update as pairs of working role and level, for example
`[{"role": "Backend", "level": 4}, {"role": "QA", "level": 2}]`.
Roles are trimmed, nonblank, unique, and at most 15 characters; levels are integers 1–5.
Omitting the list on update preserves it; `[]` clears it. A level without a working
role is rejected, including the old scalar `qualification_level`.
The preview uses the qualification matching `role_in_task` exactly. A qualification
for another role does not qualify the user for this role. Working roles differ
from access roles OWNER/TEAM/CLIENT.

Apply migration `c72a984fe610` before deploying the updated backend and frontend
together. Historical scalar levels remain in the database for manual reconciliation;
they are not returned or used in calculation because their working role is unknown.

See [working-role qualification documentation](../docs/user-role-qualifications.md)
for UI rules, API examples, role matching, and migration steps.

The optional preview field `qualification: {minimum_level: 2, preferred_level: 4}`
activates this dimension. Both levels are integers 1–5; preferred defaults to 5.
Unknown levels fail a minimum requirement, but are eligible without one.
Each addition reports `qualification` with level (omitted if unknown), score
(decimal string), and risk (`unknown`, `high` below preferred, `low` at/above it).
Standard qualification scoring uses `min(level / preferred_level, 1)`, with
zero for unknown qualification.

Single/pair search minimizes budget deviation, then maximizes average qualification
score, then uses existing person-count and ID tie breaks. Explicit role counts
match eligible users in qualification order before existing budget allocation;
unfillable requests return 422. Rates remain project user/role tariffs or default
user rates. Qualification never multiplies rates or effort. Totals remain planned
hours and planned hours times rates. Saved/draft assignments remain fixed and are
not requalified. Risk describes additions only; `exact` still means matching hours
and budget. Disabling the flag restores legacy selection and preview response
shape. In standard project mode, omitting `qualification` also restores legacy
selection.

The frontend reads `GET /v1/task/fit-estimate/options` (active owners only) and
shows qualification controls only when `qualification_enabled` is true. Old or
unavailable backends keep the controls hidden. No separate frontend flag is
needed. User creation and editing support an optional level with clearing; desktop
and mobile user lists show it. Task creation and editing offer an opt-in
qualification switch, minimum admission level, preferred level, and per-candidate
score/risk next to unchanged hours and rates. Changing the policy invalidates the
preview. Turning the switch off omits the qualification policy from the request.

On the project page, owners can open «Настройки автоподбора» and choose standard
calculation or calculation by coefficients. The owner-only endpoints
`GET /v1/project/{id}/qualification-settings` and
`PUT /v1/project/{id}/qualification-settings` read and replace the project
settings. The payload has `mode` (`standard` or `coefficients`) and a list of
`coefficients`, for example `{"role": "Backend", "level": 3, "coefficient": 0.8}`.
Each pair must be unique. Coefficients range from 0 to 1 with up to three decimal
places. Coefficient mode applies saved values automatically to matching roles
and levels on every task preview and uses standard scoring for other pairs.
Standard mode keeps saved rows available for later use.
