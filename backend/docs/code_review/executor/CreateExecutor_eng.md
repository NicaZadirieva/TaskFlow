# Refactor: DB access only in repositories, service orchestrates

Three violations of the rule in the current `create_executor`:

1. `self.executor_repo.db_session.execute(select(Executor...))` — raw SQL in the service.
2. `require_qualified_roles(self.executor_repo.db_session, ...)` — the validator receives a session and runs a `LEFT JOIN user_qualifications` itself.
3. `existing_roles = list(await ...)` — same as #1, and returns `Row` objects instead of pairs.

Fix: move all queries into repositories, turn `require_qualified_roles` into a **pure** validator (no `session`), and make the service orchestrate.

---

## 1. Type aliases (shared module)

```python
from typing import TypeAlias

UserId: TypeAlias = int
TenantId: TypeAlias = int
RoleName: TypeAlias = str
TaskId: TypeAlias = int

UserRolePair: TypeAlias = tuple[UserId, RoleName]
AssignmentList: TypeAlias = list[UserRolePair]
RoleSet: TypeAlias = set[RoleName]
QualificationMap: TypeAlias = dict[UserId, RoleSet]  # key present ⇒ user found; value may be empty
```

`QualificationMap` encodes the invariant:
- `user_id not in qualified` → user not found → **404**;
- `user_id in qualified` and `role not in qualified[user_id]` → **422**;
- `user_id in qualified` and `role in qualified[user_id]` → ok.

---

## 2. New / updated repository methods

### 2.1. `ExecutorRepository` — replaces the raw select

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class ExecutorRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_roles_on_task(
        self, task_id: TaskId, tenant_id: TenantId, user_id: UserId
    ) -> AssignmentList:
        """All roles this user has on the task, active and historical."""
        result = await self.session.execute(
            select(Executor.user_id, Executor.role_in_task).where(
                Executor.task_id == task_id,
                Executor.tenant_id == tenant_id,
                Executor.user_id == user_id,
            )
        )
        return [(row.user_id, row.role_in_task) for row in result]
```

### 2.2. `QualificationRepository` — replaces the `LEFT JOIN` inside the validator

```python
class QualificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_qualified_roles(
        self, tenant_id: TenantId, user_ids: set[UserId]
    ) -> QualificationMap:
        """One query. Returns only users that exist in the tenant.

        A found user with no qualifications maps to an empty set.
        """
        if not user_ids:
            return {}

        result = await self.session.execute(
            select(User.id, UserQualification.role)
            .outerjoin(
                UserQualification,
                (UserQualification.user_id == User.id)
                & (UserQualification.tenant_id == User.tenant_id),
            )
            .where(User.tenant_id == tenant_id, User.id.in_(user_ids))
        )

        qualified: QualificationMap = {}
        user_id: UserId
        role: RoleName | None
        for user_id, role in result:
            qualified.setdefault(user_id, set())
            if role is not None:
                qualified[user_id].add(role)
        return qualified
```

Two repository methods = two SQL queries total, both outside the service. The validator does **zero** DB work.

---

## 3. Pure validator (no session, no DB)

`require_qualified_roles` becomes a synchronous function that takes already-fetched data.

```python
from fastapi import HTTPException


def require_qualified_roles(
    assignments: AssignmentList,
    qualified: QualificationMap,
    existing: AssignmentList | None = None,
) -> None:
    """Validate that every new (user_id, role) pair is a known qualification.

    Pairs already present in ``existing`` are skipped.
    Raises 404 if the user is not in ``qualified`` (i.e. not found in tenant),
    and 422 if the role is not among the user's qualifications.

    Determinism: iterates ``assignments`` in order; first failure wins.
    """
    existing_set: set[UserRolePair] = set(existing or [])

    pair: UserRolePair
    for pair in assignments:
        user_id, role = pair
        if pair in existing_set:
            continue
        if user_id not in qualified:
            raise HTTPException(404, "Assignee not found")
        if role not in qualified[user_id]:
            raise HTTPException(
                422, "Role is not in the specialist's qualifications"
            )
```

Why this shape is better than the previous version:

- **No `AsyncSession` in the signature** — trivially unit-testable.
- **No DB call** — the single query lives in `QualificationRepository`.
- Same error contract and determinism as v2: 404 before 422, order by `assignments`.
- The “user exists with zero qualifications” case is covered: `qualified[user_id] == set()` → 422.
- The “user from another tenant” case is covered: the repo filters by `tenant_id`, so the user is absent from `qualified` → 404.

> Note: the old version did the `existing_set` skip for us automatically because it also received the `session`. Now the service is responsible for passing **both** `existing` and the `qualified` map. Keep the contract in the docstring.

---

## 4. Service after refactor

```python
from typing import TypeAlias


async def create_executor(
    self,
    user_id: UserId,
    tenant_id: TenantId,
    dto: CreateExecutorRequest,
) -> tuple[Executor, User]:
    task: Task | None = await self.executor_repo.get_task_for_update(
        dto.task_id, tenant_id
    )
    if task is None:
        raise HTTPException(404, "Task not found")

    existing_user: User | None = await self.user_repo.get_by_login(
        dto.login, tenant_id
    )
    if not _is_active_assignee(existing_user):
        raise HTTPException(404, "Assignee not found")

    # Per-role lookup: one row = one (user, role) on the task.
    existing: Executor | None = await self.executor_repo.get_by_task_and_user(
        task_id=dto.task_id,
        user_id=existing_user.id,
        tenant_id=tenant_id,
        role_in_task=dto.role_in_task,
        for_update=True,
    )

    if existing is not None and not existing.removed:
        raise HTTPException(409, "User is already assigned to this task")

    if _has_assignment_version_conflict(existing, dto.version):
        raise HTTPException(409, "Assignment version is out of date")

    # Repository: all roles this user already has on the task.
    existing_pairs: AssignmentList = (
        await self.executor_repo.get_user_roles_on_task(
            task_id=dto.task_id,
            tenant_id=tenant_id,
            user_id=existing_user.id,
        )
    )

    # Repository: one query for qualifications of the users we need to check.
    assignments: AssignmentList = [(existing_user.id, dto.role_in_task)]
    qualified: QualificationMap = (
        await self.qualification_repo.get_qualified_roles(
            tenant_id=tenant_id,
            user_ids={existing_user.id},
        )
    )

    # Pure validation — no DB inside.
    # Reactivation with the same role: pair is in existing_pairs → skipped.
    # New role: pair is not in existing_pairs → validated against qualifications.
    require_qualified_roles(
        assignments=assignments,
        qualified=qualified,
        existing=existing_pairs,
    )

    if existing is not None and existing.removed:
        # No inner role check: lookup was already scoped to dto.role_in_task,
        # so a historical row with a different role is a separate row.
        existing.removed = False
        existing.remove_reason = None
        self.record_assignment(existing, user_id, "reassigned")
        if existing.hours and dto.hours:
            existing.hours = existing.hours + dto.hours
        elif dto.hours:
            existing.hours = dto.hours
        existing.planned = dto.planned
        refreshed: Executor = await self.executor_repo.save(existing)
        return refreshed, existing_user

    executor: Executor = Executor(
        tenant_id=tenant_id,
        task_id=dto.task_id,
        user_id=existing_user.id,
        role_in_task=dto.role_in_task,
        hours=dto.hours,
        planned=dto.planned,
        hourly_rate=await self.project_repo.get_hourly_rate(
            tenant_id, task.project_id, existing_user.id, dto.role_in_task
        ),
        removed=False,
        assigned_by=user_id,
    )
    self.record_assignment(executor, user_id, "assigned")
    refreshed_executor: Executor = await self.executor_repo.save(executor)
    return refreshed_executor, existing_user
```

Wiring: the service constructor gains `self.qualification_repo = QualificationRepository(session)`. The service never touches `db_session`.

---

## 5. Files touched

| File | Change |
|---|---|
| `types.py` (or module-level) | Add `UserId`, `TenantId`, `RoleName`, `TaskId`, `UserRolePair`, `AssignmentList`, `RoleSet`, `QualificationMap`. |
| `repositories/executor.py` | Add `get_user_roles_on_task`. |
| `repositories/qualification.py` | **New**: `QualificationRepository.get_qualified_roles`. |
| `services/qualifications.py` | `require_qualified_roles` — remove `session`, remove DB code, keep pure validation. |
| `services/executor.py` | `create_executor` — replace raw `session.execute` and the old validator call; inject `QualificationRepository`. |
| `tests/` | Update to call the pure validator with a `QualificationMap`; add repository tests for the new methods. |

---

## 6. Checklist for the neural network executor

1. **No `AsyncSession` inside `create_executor`.** All DB access via `self.executor_repo`, `self.user_repo`, `self.project_repo`, `self.qualification_repo`.
2. **No SQL in `require_qualified_roles`.** Signature: `(assignments, qualified, existing=None) -> None`; body is pure logic.
3. `QualificationRepository.get_qualified_roles` — one query, returns `dict[UserId, set[RoleName]]` keyed only by users that exist in `tenant_id`; found users with zero qualifications map to `set()`.
4. `ExecutorRepository.get_user_roles_on_task` — one query, returns `AssignmentList` (list of tuples), not `Row` objects.
5. Delete the unreachable `existing.role_in_task != dto.role_in_task` check inside the reactivation branch — the per-role lookup already guarantees equality there.
6. Do not add a 409 for “same user, different role” — multi-role per task is intended.
7. Do not reintroduce `user.qualifications` — qualifications come only from `user_qualifications` through `QualificationRepository`.
8. Annotate everything per §1 and §4; `mypy --strict` / `pyright` clean is DoD.
9. Do not mutate `existing` before validation succeeds.
10. Tests:
    - **Pure validator** — all AC cases without a DB; pass synthetic `QualificationMap`.
    - **`get_user_roles_on_task`** — returns `AssignmentList`; empty list for user with no rows.
    - **`get_qualified_roles`** — returns empty set for user with no qualification rows; omits users from other tenants; empty input → `{}`.
    - **Service** — spy that `create_executor` performs **no** `session.execute` directly; qualification checks still trigger exactly **one** query in `QualificationRepository` and **one** in `ExecutorRepository`, regardless of role count.