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
- Prefer `ast.Constant` over deprecated `ast.Num`, `ast.Str`, etc..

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