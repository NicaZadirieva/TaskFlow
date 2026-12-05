Fixed formatting only. I kept the Russian source text unchanged.

Main fixes:
- Closed the unterminated Python code block after the “forbidden” example.
- Added the missing “required” example so the contrast is complete.
- Corrected `etc..` → `etc.`.
- Added backticks around `argparse.BooleanOptionalAction`.
- Note: the `2.1`–`2.10` subsection numbering under `## Правила организации кода` is structurally inconsistent (there is no section `2`). I left it as-is to avoid changing content; renumber if desired.

````markdown
## Deprecated Constructions (Python / FastAPI)

**Never use deprecated constructions.**

Do not introduce, preserve, copy, or reintroduce deprecated APIs, syntax, decorators,
configuration keys, or patterns—even when they appear in existing code or training
data. LLMs were trained on millions of legacy Python codebases and will default to
deprecated habits unless explicitly constrained.

### 1. Pydantic: v2 only
- **Forbidden**: `@validator`, `@root_validator`, `Config` inner class, `.dict()`,
  `.json()`, `.parse_obj()`, `.from_orm()`, `orm_mode = True`.
- **Required**: `@field_validator`, `@model_validator`, `model_config`,
  `.model_dump()`, `.model_validate()`, `from_attributes = True`.
- Never import from `pydantic.v1` or use the v1 compatibility layer.
- Field annotations must use native Python types (`str`, `int`, `list[str]`), not
  deprecated `pydantic.Field(...)` signatures.

### 2. SQLAlchemy 2.0 only
- Do not use legacy `Query` API, `session.query(Model)`, or 1.x-style declarative
  patterns where 2.0 style is available.
- Use `select()`, `session.execute(...)`, `Mapped[]` / `mapped_column()`, and
  async sessions consistently.

### 3. FastAPI
- Do **not** use `@app.on_event("startup")` / `@app.on_event("shutdown")`—use
  the `lifespan` context manager.
- Do **not** use deprecated parameters such as `response_model_skip_defaults`;
  use `response_model_exclude_unset` instead.
- Do **not** use `jsonable_encoder`'s deprecated `sqlalchemy_safe` parameter.
- For marking REST endpoints deprecated, use FastAPI's own `deprecated=True` on the
  route decorator—not an SDK/third-party `@deprecated` decorator.

### 4. Python language & stdlib
- Do not use constructs that emit `DeprecationWarning` or are scheduled for removal
  (e.g., `ast` legacy node classes; `argparse.BooleanOptionalAction` params
  deprecated in 3.14).
- Prefer `ast.Constant` over deprecated `ast.Num`, `ast.Str`, etc.

### 5. Async correctness (not technically "deprecated," but a related legacy habit)
- Never call blocking libraries (`requests`, synchronous file I/O) directly inside
  an `async def` route; use `httpx.AsyncClient`, `aiofiles`, or run in a threadpool.

### Enforcement rules
- **Turn deprecation warnings into errors in tests**:
  `python -W error::DeprecationWarning -m pytest`.
- Never suppress deprecations with `warnings.filterwarnings("ignore")`,
  `@pytest.mark.filterwarnings("ignore::DeprecationWarning")`, or `# type: ignore`
  unless explicitly approved.
- Run `ruff check .` and `mypy .` as non-negotiable verification steps.
- If no documented replacement exists, stop and ask—do not guess.
- Treat newly introduced deprecation warnings as blocking issues in code review.

### Quick reference — common migrations
| Deprecated (v1/legacy) | Current (v2 / 2.0) |
|---|---|
| `@validator` | `@field_validator` |
| `@root_validator` | `@model_validator` |
| `class Config:` | `model_config = ConfigDict(...)` |
| `.dict()` / `.json()` | `.model_dump()` / `.model_dump_json()` |
| `.parse_obj()` | `.model_validate()` |
| `orm_mode = True` | `from_attributes = True` |
| `session.query(Model)` | `session.execute(select(Model))` |
| `@app.on_event("startup")` | `lifespan=...` |

## Readability: No Complex Constructions (Python / FastAPI)

**Do not write complex constructions. Divide them into simple, readable functions.**

Complexity hides bugs and makes review harder. When a piece of logic has more than
one branch, extract it into a named function with early returns.

### Rules

- **No nested conditional expressions.** A Python ternary
  (`a if cond else b`) may contain at most one condition. For two or more,
  extract a function with `if` / `return`.
- **Prefer early returns / guard clauses over nested `if` / `else`.** Flat
  `if (...) : return ...` sequences read top-to-bottom and remove indentation
  pyramids. Nesting depth inside a function body must not exceed 2.
- **No complex boolean expressions in `if`.** If a condition contains more than one
  `and` / `or`, extract a well-named predicate function (`is_order_visible_to`).
- **FastAPI route handlers stay thin.** The body should be
  `validate → call service → return`. Move any branching, pricing, status, or
  persistence logic into a service / dependency / pure helper. If a handler exceeds
  ~15 lines or has more than one branch, extract.
- **No deeply nested comprehensions or lambdas.** Prefer a `for` loop, or extract
  the inner expression into a named function.
- **Validators stay simple.** A Pydantic `field_validator` / `model_validator`
  should call small named helpers; do not inline multi-branch business rules.
- **Name the function after the question it answers**, not the mechanism:
  `hourly_rate_text`, not `format_rate`.
- **Keep functions pure when possible.** Pass dependencies as arguments instead of
  closing over globals, so the function is testable in isolation.
- **One function, one job.** If a helper needs a comment explaining a branch, split it.

### Example — forbidden (nested conditional expression)

```python
def hourly_rate_text(rates: RatesState, rate: float | None) -> str:
    return (
        "не удалось загрузить" if rates.error
        else "загрузка…" if rates.fetching
        else "не задана" if rate is None
        else f"{rate} ₽/ч"
    )
```

### Example — required (flat, one branch per function)

```python
def hourly_rate_text(rates: RatesState, rate: float | None) -> str:
    if rates.error:
        return "не удалось загрузить"
    if rates.fetching:
        return "загрузка…"
    if rate is None:
        return "не задана"
    return f"{rate} ₽/ч"
```

## Правила организации кода

Выведены из этого рефакторинга; применимы к любому сервису с бизнес-сценариями.

### 2.1. Одна фича — одна функция

- Каждая функция выполняет **одну бизнес-операцию**, имя читается как название теста: `test_<function>_<scenario>`.
- Оркестратор (`invite`, `accept`) — только композиция вызовов, без бизнес-логики.
- Ветка `if/else` в оркестраторе → два helper'а, возвращающих результат. `return` — в оркестраторе.

### 2.2. Вложенность

- Оркестратор: `try` оборачивает **один** вызов (`await self._accept_flow(dto)`), не 12 строк бизнес-логики.
- Приватные функции: уровень отступа ≤ 1. `try/except` допустим только вокруг **одной атомарной операции** (flush → send → commit).
- Если внутри функции появляется `if` с телом > 1 строки — это кандидат на вынос.

### 2.3. Именование

| Роль | Префикс | Пример |
| :--- | :--- | :--- |
| Проверка входа | `_ensure_`, `_validate_` | `_ensure_owner`, `_validate_invitation_expiry` |
| Чтение | `_find_`, `_load_`, `_reload_` | `_load_valid_inviter` |
| Мутация | глагол | `_assign_existing_member`, `_build_invited_user` |
| Чтение + lock | `_lock_` | `_lock_invitation_task` |

- Никаких `do_`, `handle_`, `process_`, `perform_`.
- Имя отражает бизнес-операцию, а не HTTP-метод.
- `assert_*` — только в тестах; в коде — `_validate_`/`_ensure_`.

### 2.4. Разделение проверок и мутаций

- `_validate_*`, `_ensure_*`, `_load_*` — **не пишут** в БД. Бросают `HTTPException` или возвращают значение.
- `_assign_*`, `_build_*`, `_register_*` — **только пишут** (или создают объект). Не валидируют.
- Оркестратор чередует: проверка → проверка → ... → одна мутация. Так тесты на проверки не требуют БД.

### 2.5. Ранний fail-fast

- Валидация `dto` (name/password/email) — **до** любых обращений к БД и lock'ов.
- Lock task'а удерживается до конца транзакции; сокращение времени удержания — прямое снижение contention.
- Порядок в `_accept_flow`: `validate_dto` → `find` → `lock` → `reload` → `expiry` → `inviter` → `email_free` → `mutate`.

### 2.6. Один источник правды

- Формат токена — одна функция (`hash_token`), не `hashlib.sha256(...)` по месту.
- Время — одна функция (`_utcnow()`), не `datetime.now(UTC)` в нескольких местах.
- Срок действия — одно место (`_create_or_replace_invitation`).
- Построение `CreateExecutorRequest` — одна функция, не дублируется между «existing» и «invited» ветками.

### 2.7. Тестируемость как критерий выделения

- Чистые функции (`_build_invited_user`, `_normalize_email`, `_validate_*`) тестируются без БД и без моков.
- Функции с одним побочным эффектом (`_assign_*`, `_send_invitation_and_commit`) тестируются с одним моком.
- Оркестраторы тестируются на композицию: «вызван ли helper X при условии Y».
- Если функцию трудно протестировать без «проваливания внутрь» — её границы выбраны неверно.

### 2.8. Консистентность сигнатур

- Если одна функция принимает `session` явно, а другая читает `self.repo.session` — это баг дизайна. Выбрать одно.
- `**overrides` — для редко используемых полей; явные параметры — для тех, что меняются в большинстве вызовов.
- Возвращать ровно то, что нужно вызывающему коду. `Literal` с одним значением — не тип, а шум.
- `_ensure_*` возвращает сущность (`actor`), если в будущем это может понадобиться для chaining.

### 2.9. Обработка ошибок

- `except IntegrityError` — различать источник (user vs executor), иначе сообщение врёт клиенту.
- Один `try/except` на оркестратор — одна точка rollback. Внутри helper'ов rollback не делается.
- Долгие побочные эффекты (отправка письма) — с явным документированием ограничений (письмо ушло, commit упал).

### 2.10. Документирование неочевидного

- Граница транзакции (кто коммитит) — в docstring класса, а не «по умолчанию».
- Известные race conditions (outbox) — в docstring функции, а не в голове автора.
- TODO в коде — либо закрыть в этом PR, либо перенести в issue. Не оставлять «одна вложенность» в комментариях, если рефакторинг уже сделал это.
````