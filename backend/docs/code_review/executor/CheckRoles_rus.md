# Feature Context: `require_qualified_roles` (v2 — без legacy, без JSON)

Документ для передачи нейросети как контекст при рефакторинге кода и исправлении замечаний code review.

---

## 1. Изменения относительно v1

| Аспект | v1 | v2 |
|---|---|---|
| Хранение квалификаций | `User.qualifications` — JSON-массив `[{"role": "..."}]` | Отдельная таблица `user_qualifications` |
| Legacy single-role | Пропускался без проверки | **Удалено.** Все роли проверяются одинаково |
| Исторические роли | Пропускались через `existing` | Остаются: `existing` — это факт из БД (активные/удалённые назначения), но проверка теперь едина |
| Сравнение ролей | `in` по set из JSON | `EXISTS`/`IN` по таблице в том же запросе |

**Принцип:** функция больше не знает про «одну роль» и не делает исключений. Квалификация — это нормализованная связь M:N.

---

## 2. Модель данных

### 2.1. Новая таблица

```python
class UserQualification(Base):
    __tablename__ = "user_qualifications"

    user_id: int = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: str = mapped_column(String(64), primary_key=True)
    tenant_id: int = mapped_column(ForeignKey("tenants.id"), nullable=False, index=True)
    created_at: datetime = mapped_column(server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_user_qualifications_user_tenant", "user_id", "tenant_id"),
    )
```

- Составной PK `(user_id, role)` — роль уникальна для пользователя.
- `tenant_id` дублируется для явной изоляции и быстрых фильтров (можно убрать при уверенности в FK на `users.tenant_id`).
- `User.qualifications` (JSON) **удаляется** — соответствующая миграция переносит данные и дропает колонку.

### 2.2. Миграция (для контекста нейросети)

1. Создать `user_qualifications`.
2. Backfill: распаковать `users.qualifications` JSON → строки.
3. Удалить колонку `users.qualifications` (вместе с моделью и типом `JSON`).
4. Убедиться, что `User` больше не содержит `qualifications`.

---

## 3. Сигнатура и контракт

```python
async def require_qualified_roles(
    session: AsyncSession,
    tenant_id: int,
    assignments: list[tuple[int, str]],   # добавляемые (user_id, role)
    existing: list[tuple[int, str]] | None = None,  # уже активные/исторические (user_id, role)
) -> None:
```

- Возвращает `None` при успехе.
- Бросает `HTTPException` (§5).
- Побочных эффектов нет.

---

## 4. Алгоритм

```
assignments = assignments or []
existing_set = set(existing or [])

# 1. Отобрать пары, требующие проверки: не в existing_set
to_check = {(u, r) for (u, r) in assignments if (u, r) not in existing_set}
if not to_check:
    return

user_ids = {u for u, _ in to_check}

# 2. Один запрос: пользователи tenant + их роли (JOIN с user_qualifications)
rows = SELECT u.id AS user_id, q.role AS role
       FROM users u
       LEFT JOIN user_qualifications q
              ON q.user_id = u.id AND q.tenant_id = u.tenant_id
       WHERE u.tenant_id = :tenant_id AND u.id IN :user_ids

# 3. Разложить в dict
found_users: set[int] = set()
qualified: dict[int, set[str]] = defaultdict(set)
for user_id, role in rows:
    found_users.add(user_id)
    if role is not None:
        qualified[user_id].add(role)

# 4. Валидация в порядке assignments (детерминизм ошибок)
for (u, r) in assignments:
    if (u, r) in existing_set:
        continue
    if u not in found_users:
        raise HTTPException(404, "Assignee not found")
    if r not in qualified.get(u, set()):
        raise HTTPException(422, "Role is not in the specialist's qualifications")
```

Ключевое: **один SQL-запрос на вызов**, независимо от числа пользователей и ролей. Никаких `session.scalar` в цикле, никаких `getattr(user, "qualifications")`.

---

## 5. Контракт ошибок

| Код | Сообщение | Когда |
|---|---|---|
| 404 | `"Assignee not found"` | Пользователь `(user_id, tenant_id)` отсутствует, и пара подлежит проверке |
| 422 | `"Role is not in the specialist's qualifications"` | Пользователь найден, пары `(user_id, role)` нет в `user_qualifications` |

**Приоритеты:**
- Для одной пары — 404 раньше 422.
- Порядок ошибок — по `assignments`.
- Сравнение ролей — точное.

---

## 6. Инварианты

1. **Tenant-изоляция.** Пользователь другого tenant → `404`. Фильтр `u.tenant_id = :tenant_id` в SQL.
2. **Идемпотентность.** Повторный вызов не меняет состояние.
3. **Skip без БД.** Пары из `existing_set` не участвуют в запросе.
4. **Дубли схлопываются** на уровне set.
5. **Детерминизм** по `assignments`.
6. **Один SQL-запрос** на вызов (после skip-фильтрации).
7. **Нет legacy-ветки.** Single-role тоже проверяется.
8. **Нет JSON.** Источник истины — `user_qualifications`.

---

## 7. Acceptance Criteria

| # | Вход | Ожидание |
|---|---|---|
| 1 | `assignments=[]` | no-op, SQL не выполняется |
| 2 | Все пары в `existing` | no-op, SQL не выполняется |
| 3 | Одна роль, есть в `user_qualifications` | успех, 1 SQL-запрос |
| 4 | Одна роль, нет в `user_qualifications` | **422** (legacy больше не bypass) |
| 5 | Две роли, обе квалифицированы | успех, 1 SQL-запрос |
| 6 | Две роли, одной нет | 422 на отсутствующей |
| 7 | Две роли, первая отсутствует во второй — порядок `assignments` определяет, какая роль в ошибке | детерминизм |
| 8 | Пользователь отсутствует (любое число ролей) | 404 |
| 9 | Пользователь есть, но в другом tenant | 404 |
| 10 | Смешанный список: `u1` валиден, `u2` отсутствует | 404 на `u2`, 1 SQL-запрос |
| 11 | Роль отличается регистром | 422 |
| 12 | Дубль `(u,r)` в `assignments` | схлопывается, один SQL-запрос |
| 13 | После удаления: `existing=[(u,A)]`, добавляем `(u,B)`, `B` валидна | успех, проверяется только `B` |
| 14 | После удаления: `existing=[(u,A)]`, добавляем `(u,B)`, `B` не валидна | 422 на `B` |
| 15 | Пользователь без единой записи в `user_qualifications`, любая роль | 422 |
| 16 | 100 пользователей, 1 роль каждому | успех, **1 SQL-запрос** (проверка N+1) |

---

## 8. Что исправить в текущем коде (по code review)

### 8.1. Удалить JSON-зависимость
- Убрать `user.qualifications` из модели `User`.
- Убрать `{entry["role"] for entry in user.qualifications}`.
- Заменить источником истины на `user_qualifications` (§2).

### 8.2. Убрать legacy-ветку
- Удалить условие `if len(roles[user_id]) < 2: continue`.
- Удалить `roles`-агрегацию как отдельную структуру — она больше не нужна для bypass; оставить только `existing_set`.

### 8.3. Убрать N+1
- Заменить цикл с `session.scalar` на **один** `SELECT ... JOIN user_qualifications` (§4).
- Кеш `dict[int, User]` не нужен — данные уже в одном результате.

### 8.4. `existing or []` — вычислять один раз
```python
existing_set: set[tuple[int, str]] = set(existing or [])
```

### 8.5. Убрать вводящий в заблуждение комментарий и `TODO`
- Комментарий «роль есть у пользователя и добавленных на текущий момент ролей — нет» не соответствует логике.
- `# TODO: добавить выше для оптимизации` — не нужен после §8.3.

### 8.6. Явная валидация входа
- `assignments = assignments or []` в начале функции.
- `user_ids = {u for u, _ in to_check}` — не пустой (иначе ранний `return`).

### 8.7. Тесты
- Проверять **число SQL-запросов**: 0 для no-op, 1 для проверяемых сценариев (см. AC #1, #2, #16).
- Проверять, что `User` в коде больше не имеет `qualifications` (стат. проверка / grep-тест в CI).
- Проверять миграцию: backfill из JSON → таблица, drop колонки.

---

## 9. Out of scope

- UI для управления квалификациями.
- Нормализация ролей (регистр, пробелы, синонимы).
- Конфликт `409` при переназначении через карточку задачи.
- Формирование `existing` — ответственность вызывающего кода.
- Обратная совместимость с `User.qualifications` — колонка удаляется, legacy-назначения без квалификации больше не допускаются.

---

## 10. Инструкция для нейросети-исполнителя

1. Не сохраняй legacy single-role bypass — его нет в v2.
2. Не обращайся к `user.qualifications` — колонки больше нет.
3. Используй **один** SQL-запрос с `JOIN user_qualifications` (§4); никаких `session.scalar` в цикле.
4. Соблюдай инварианты §6 и AC §7 — они не обсуждаются.
5. Каждый пункт §8 — отдельный diff.
6. Не меняй сигнатуру и контракт ошибок (§3, §5).
7. Обновляй тесты: число SQL-запросов и отсутствие `qualifications` в модели.