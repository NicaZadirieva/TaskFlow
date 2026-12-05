# Feature Context: `require_qualified_roles` (v2 — no legacy, no JSON)

Document to provide to the neural network as context during code refactoring and fixing code review comments.

---

## 1. Changes relative to v1

| Aspect | v1 | v2 |
|---|---|---|
| Qualification storage | `User.qualifications` — JSON array `[{"role": "..."}]` | Separate table `user_qualifications` |
| Legacy single-role | Skipped without validation | **Removed.** All roles are validated uniformly |
| Historical roles | Skipped via `existing` | Kept: `existing` is a fact from the DB (active/deleted assignments), but validation is now uniform |
| Role comparison | `in` over a set from JSON | `EXISTS`/`IN` over the table in the same query |

**Principle:** the function no longer knows about “one role” and makes no exceptions. A qualification is a normalized M:N relation.

---

## 2. Data model

### 2.1. New table

```python
from datetime import datetime
from sqlalchemy import ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column


class UserQualification(Base):
    __tablename__ = "user_qualifications"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(64), primary_key=True)
    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_user_qualifications_user_tenant", "user_id", "tenant_id"),
    )
```

### 2.2. Type aliases (place in the module or `types.py`)

```python
from typing import NewType, TypeAlias

UserId: TypeAlias = int
RoleName: TypeAlias = str
TenantId: TypeAlias = int

UserRolePair: TypeAlias = tuple[UserId, RoleName]
AssignmentList: TypeAlias = list[UserRolePair]
RoleSet: TypeAlias = set[RoleName]
UserQualificationMap: TypeAlias = dict[UserId, RoleSet]
```

- `UserRolePair` = `tuple[int, str]` — explicit and readable.
- `AssignmentList` / `RoleSet` / `UserQualificationMap` remove `list[tuple[int, str]]` noise from signatures and bodies.
- Optional inputs stay `AssignmentList | None` — no `Optional[...]` wrapper.

### 2.3. Migration (for neural network context)

1. Create `user_qualifications`.
2. Backfill: unpack `users.qualifications` JSON → rows.
3. Drop the `users.qualifications` column (together with the model and the `JSON` type).
4. Ensure that `User` no longer contains `qualifications`.

---

## 3. Signature and contract

```python
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException


async def require_qualified_roles(
    session: AsyncSession,
    tenant_id: TenantId,
    assignments: AssignmentList,
    existing: AssignmentList | None = None,
) -> None:
    ...
```

- Returns `None` on success.
- Raises `HTTPException` (§5).
- No side effects.

---

## 4. Algorithm (with type annotations)

```python
from collections import defaultdict


async def require_qualified_roles(
    session: AsyncSession,
    tenant_id: TenantId,
    assignments: AssignmentList,
    existing: AssignmentList | None = None,
) -> None:
    assignments = assignments or []
    existing_set: set[UserRolePair] = set(existing or [])

    # 1. Pairs that require validation: not in existing_set
    to_check: set[UserRolePair] = {
        (user_id, role)
        for user_id, role in assignments
        if (user_id, role) not in existing_set
    }
    if not to_check:
        return

    user_ids: set[UserId] = {user_id for user_id, _ in to_check}

    # 2. One query: tenant users + their roles (LEFT JOIN user_qualifications)
    rows: list[tuple[UserId, RoleName | None]] = (
        await session.execute(
            select(User.id, UserQualification.role)
            .outerjoin(
                UserQualification,
                (UserQualification.user_id == User.id)
                & (UserQualification.tenant_id == User.tenant_id),
            )
            .where(User.tenant_id == tenant_id, User.id.in_(user_ids))
        )
    ).all()

    # 3. Flatten into typed dicts
    found_users: set[UserId] = set()
    qualified: UserQualificationMap = defaultdict(set)
    user_id: UserId
    role: RoleName | None
    for user_id, role in rows:
        found_users.add(user_id)
        if role is not None:
            qualified[user_id].add(role)

    # 4. Validate in assignments order (error determinism)
    pair: UserRolePair
    for pair in assignments:
        user_id, role = pair
        if pair in existing_set:
            continue
        if user_id not in found_users:
            raise HTTPException(404, "Assignee not found")
        if role not in qualified.get(user_id, set()):
            raise HTTPException(
                422, "Role is not in the specialist's qualifications"
            )
```

Key points:
- **One SQL query per call**, regardless of the number of users and roles.
- `rows` annotated as `list[tuple[UserId, RoleName | None]]` — `None` role comes from `LEFT JOIN` when a user has no qualifications.
- Locals `user_id`, `role`, `pair` are explicitly annotated to help strict type checkers (`mypy --strict`, `pyright`) with loop variable inference.
- No `session.scalar` in a loop, no `getattr(user, "qualifications")`.

---

## 5. Error contract

| Code | Message | When |
|---|---|---|
| 404 | `"Assignee not found"` | User `(user_id, tenant_id)` is absent and the pair is subject to validation |
| 422 | `"Role is not in the specialist's qualifications"` | User is found, but the pair `(user_id, role)` is not in `user_qualifications` |

**Priorities:**
- For a single pair — 404 before 422.
- Error order — by `assignments`.
- Role comparison — exact.

---

## 6. Invariants

1. **Tenant isolation.** A user from another tenant → `404`. Filter `u.tenant_id = :tenant_id` in SQL.
2. **Idempotency.** A repeated call does not change state.
3. **Skip without DB.** Pairs from `existing_set` do not participate in the query.
4. **Duplicates collapse** at the set level.
5. **Determinism** by `assignments`.
6. **One SQL query** per call (after skip filtering).
7. **No legacy branch.** Single-role is validated too.
8. **No JSON.** The source of truth is `user_qualifications`.

---

## 7. Acceptance Criteria

| # | Input | Expectation |
|---|---|---|
| 1 | `assignments=[]` | no-op, SQL is not executed |
| 2 | All pairs are in `existing` | no-op, SQL is not executed |
| 3 | One role, present in `user_qualifications` | success, 1 SQL query |
| 4 | One role, absent from `user_qualifications` | **422** (legacy is no longer bypassed) |
| 5 | Two roles, both qualified | success, 1 SQL query |
| 6 | Two roles, one absent | 422 on the absent one |
| 7 | Two roles, the first absent in the second — `assignments` order determines which role appears in the error | determinism |
| 8 | User absent (any number of roles) | 404 |
| 9 | User exists, but in another tenant | 404 |
| 10 | Mixed list: `u1` valid, `u2` absent | 404 on `u2`, 1 SQL query |
| 11 | Role differs by case | 422 |
| 12 | Duplicate `(u,r)` in `assignments` | collapses, one SQL query |
| 13 | After deletion: `existing=[(u,A)]`, add `(u,B)`, `B` is valid | success, only `B` is validated |
| 14 | After deletion: `existing=[(u,A)]`, add `(u,B)`, `B` is invalid | 422 on `B` |
| 15 | User with no records in `user_qualifications`, any role | 422 |
| 16 | 100 users, 1 role each | success, **1 SQL query** (N+1 check) |

---

## 8. What to fix in the current code (from code review)

### 8.1. Remove the JSON dependency
- Remove `user.qualifications` from the `User` model.
- Remove `{entry["role"] for entry in user.qualifications}`.
- Replace the source of truth with `user_qualifications` (§2).

### 8.2. Remove the legacy branch
- Delete the condition `if len(roles[user_id]) < 2: continue`.
- Delete the `roles` aggregation as a separate structure — it is no longer needed for bypass; keep only `existing_set`.

### 8.3. Remove N+1
- Replace the loop with `session.scalar` by **one** `SELECT ... JOIN user_qualifications` (§4).
- A `dict[int, User]` cache is not needed — the data is already in one result.

### 8.4. `existing or []` — compute once
```python
existing_set: set[UserRolePair] = set(existing or [])
```

### 8.5. Remove the misleading comment and `TODO`
- The comment “the role exists for the user and among the currently added roles — no” does not match the logic.
- `# TODO: add above for optimization` — not needed after §8.3.

### 8.6. Explicit input validation
- `assignments = assignments or []` at the beginning of the function.
- `user_ids: set[UserId] = {user_id for user_id, _ in to_check}` — not empty (otherwise early `return`).

### 8.7. Add explicit type annotations everywhere
- Public signature uses `TenantId`, `AssignmentList`, `AssignmentList | None` (§2.2, §3).
- Locals in the body are annotated as in §4 (`existing_set`, `to_check`, `user_ids`, `rows`, `found_users`, `qualified`, loop vars).
- No bare `dict`, `list`, `set`, `tuple` in the body without parameters.
- Run `mypy --strict` and `pyright` — zero errors is part of DoD.

### 8.8. Tests
- Check the **number of SQL queries**: 0 for no-op, 1 for validated scenarios (see AC #1, #2, #16).
- Check that `User` in the code no longer has `qualifications` (static check / grep test in CI).
- Check the migration: backfill from JSON → table, drop column.
- Type-check tests themselves with `mypy --strict` — fixtures and mocks annotated (`AsyncSession` mocks typed via `unittest.mock.AsyncMock` + `cast`).

---

## 9. Out of scope

- UI for managing qualifications.
- Role normalization (case, spaces, synonyms).
- `409` conflict when reassigning via the task card.
- Formation of `existing` — responsibility of the calling code.
- Backward compatibility with `User.qualifications` — the column is dropped, legacy assignments without qualification are no longer allowed.

---

## 10. Instructions for the neural network executor

1. Do not preserve the legacy single-role bypass — it does not exist in v2.
2. Do not access `user.qualifications` — the column no longer exists.
3. Use **one** SQL query with `LEFT JOIN user_qualifications` (§4); no `session.scalar` in a loop.
4. Follow the invariants in §6 and AC in §7 — they are non-negotiable.
5. Each item in §8 is a separate diff.
6. Do not change the signature or the error contract (§3, §5).
7. **Add explicit type annotations** as in §2.2 and §4; no bare generics in the body.
8. Update tests: number of SQL queries, absence of `qualifications` in the model, and `mypy --strict` / `pyright` clean.