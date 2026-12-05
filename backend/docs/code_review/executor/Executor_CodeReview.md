# Code Review Codex — `app/executor/service.py` + `app/task/access.py`

## 0. Контекст
`ExecutorService` — назначение исполнителей на задачи, учёт часов,
корректировки записей, soft-delete и реассайн.
Критичные инварианты:
- Все операции в рамках `tenant_id`.
- Изменения `Executor.hours` и `TaskActivity` атомарны (одна транзакция,
  rollback при ошибке).
- Часы нельзя править без `details.edit_allowed == True` и `approved_by`.
- Реактивация soft-deleted назначения не создаёт дубль.
- **DB-доступ только в репозиториях; сервис оркестрирует. Валидаторы —
  чистые функции без `AsyncSession`.**

Связанные спецификации:
- `CheckRoles_eng.md` — `require_qualified_roles` v2 (нормализованная
  таблица `user_qualifications`, без legacy, без JSON, один SQL-запрос).
- `CreateExecutor_eng.md` — развязка `create_executor`: DB только через
  репозитории, `require_qualified_roles` → чистая функция.

## 1. Открытые TODO (обязательны к обсуждению в PR)

### 1.1. Именование и мелкие правки (PR-A)
1. `_is_active_assignee` — переименовать в `_is_assignable_user` /
   `_is_valid_assignee`. Смысл — «пользователь, которого можно назначить»,
   а не «активный».
2. `_has_assignment_version_conflict` — переименовать в
   `_is_stale_assignment_version`.
3. `correct_hours_entry`: повторный `get_hours_entry` после
   `lock_work_tasks` — обосновать или устранить. Первый вызов без
   `FOR UPDATE` → `details` мог измениться. Решение: единый
   `SELECT ... FOR UPDATE` до всех проверок.
4. `correct_hours_entry`: `kind="hours_corrected"` — ввести
   `TaskActivityKind(str, Enum)`, убрать литералы.
5. `correct_hours_entry`: ветка `else {}` для `local_started_at` —
   покрыть тестом или удалить как недостижимую.
6. `get_user_hourly_rate` — описать стратегию выбора ставки в README
   (приоритет: назначение → роль → проект). Переименовать в
   `resolve_hourly_rate`.
7. `change_hours_to_task` — описать стратегию изменения плановых часов
   в README. Переименовать в `update_planned_hours` (метод меняет и
   `hours`, и `planned`).
8. `create_executor` — вынести реактивацию в `_reactivate_assignment(...)`.
   После PR-9 (см. ниже) тело метода сократится, вынос станет тривиальным.

### 1.2. `require_qualified_roles` v2 (PR-B, спец. `CheckRoles_eng.md`)
9. **Убрать JSON.** Удалить `User.qualifications` из модели, убрать
   `{entry["role"] for entry in user.qualifications}`. Источник истины —
   таблица `user_qualifications` (§2 CheckRoles).
10. **Убрать legacy-ветку.** Удалить `if len(roles[user_id]) < 2: continue`.
    Все роли валидируются единообразно.
11. **Убрать N+1.** Заменить цикл с `session.scalar` на **один**
    `SELECT ... LEFT JOIN user_qualifications` (§4 CheckRoles).
12. **Типы.** Добавить алиасы `UserId`, `TenantId`, `RoleName`,
    `TaskId`, `UserRolePair`, `AssignmentList`, `RoleSet`,
    `QualificationMap` в общий `types.py` (§2.2 CheckRoles).
13. **Миграция.** Создать `user_qualifications`, backfill из JSON,
    дропнуть `users.qualifications` вместе с моделью и типом `JSON`
    (§2.3 CheckRoles).

### 1.3. Развязка `create_executor` (PR-C, спец. `CreateExecutor_eng.md`)
14. **Убрать сырой SQL из сервиса.** `self.executor_repo.db_session
    .execute(select(Executor...))` → `ExecutorRepository
    .get_user_roles_on_task(...)` (§2.1 CreateExecutor).
15. **Ввести `QualificationRepository`.** Один запрос
    `get_qualified_roles(tenant_id, user_ids) -> QualificationMap`
    (§2.2 CreateExecutor). Инжектить в сервис.
16. **`require_qualified_roles` — чистая функция.** Убрать `AsyncSession`
    из сигнатуры, убрать любой DB-доступ внутри. Сигнатура:
    `(assignments, qualified, existing=None) -> None` (§3 CreateExecutor).
17. **Удалить мёртвую проверку.** В реактивации убрать
    `if existing.role_in_task != dto.role_in_task: raise 409 ...` —
    lookup уже scoped по `dto.role_in_task`, ветка недостижима
    (§6.5 CreateExecutor).
18. **Не мутировать `existing` до успешной валидации.** Сначала
    `require_qualified_roles(...)`, только потом `existing.removed = False`
    и т.д. (§6.9 CreateExecutor).

## 2. Потенциальные баги / риски

### 2.1. `correct_hours_entry`
- [ ] Первый `get_hours_entry` без `FOR UPDATE` → грязное чтение
      `details`. Либо убрать первый вызов, либо сразу `for_update=True`
      (TODO #3).
- [ ] Сравнение `entry.details.get("assignment_id") != assignment.id` —
      в JSON может лежать `str`. Нормализовать через `int(...)`.
- [ ] `previous = Decimal(entry.details["hours"])` — `KeyError` при
      отсутствии поля. Использовать `.get("hours", "0")`.
- [ ] `assignment.hours` может быть `None` при `previous > 0` —
      проверить кейс `assignment.hours is None`.
- [ ] `mark_overtime_estimates(..., user.id, user.id)` — два одинаковых
      аргумента подряд, вероятно, опечатка (assignee vs actor).
- [ ] `approved_by` не сбрасывается после успешной правки. Уточнить
      контракт аудита.

### 2.2. `change_hours_to_task`
- [ ] `not _is_current_assignment` → `return None` — клиент не отличит
      «не найдено» от «не изменено». Либо 404, либо явный `Result`.
- [ ] Нет валидации `dto.hours >= 0` и верхней границы (в
      `correct_hours_entry` граница `9999.99` есть).

### 2.3. `get_user_hourly_rate`
- [ ] Не фильтрует по `assignment_id` / `role_in_task` → при нескольких
      назначениях вернёт «случайную» ставку (TODO #6).

### 2.4. `create_executor` (до PR-C)
- [ ] `existing_roles = list(await ...)` возвращает `Row`-объекты, а не
      `tuple[int, str]`. Аннотация `AssignmentList` врёт. Исправить в
      рамках PR-C (§2.1 CreateExecutor).
- [ ] При реактивации не обновляются `hourly_rate` и `assigned_by` —
      осознанно? Задокументировать.
- [ ] `_has_assignment_version_conflict` проверяется только для
      активных назначений; для `removed=True` версия игнорируется.
      Уточнить контракт оптимистичной блокировки.
- [ ] Мёртвая проверка `existing.role_in_task != dto.role_in_task`
      (TODO #17).
- [ ] Нет `require_qualified_roles` для реактивации в
      `reassign_user_to_task` (в отличие от `create_executor`).

### 2.5. `record_assignment`
- [ ] Пишет `executor.role_in_task` даже при `kind="removed"` — при
      последующем изменении роли историческая запись «поедет».
      Замораживать роль в `details` на момент события.

### 2.6. `get_assignment_hours_response`
- [ ] Параметры `task_id`, `user_id` дублируют `executor.task_id` /
      `executor.user_id`, но не используются. Удалить либо валидировать
      соответствие.

## 3. Стиль / структура
- [ ] `change_work_schedule` объявлен до `__init__` — перенести вниз.
- [ ] Разнобой в возвращаемых типах: `create_executor` → кортеж,
      `change_hours_to_task` → `Executor | None`,
      `reassign_user_to_task` → `Executor` + `HTTPException`. Единая
      политика (всегда исключения или всегда Optional).
- [ ] Комментарии-разделители `# -------- Soft Delete ...
      ------------` и `# --------- Reassigned User ...
      ----------` — оформить одинаково.
- [ ] Магические числа `24`, `9999.99` → константы
      `MAX_HOURS_PER_ENTRY`, `MAX_ASSIGNMENT_HOURS`.
- [ ] `can_add_assignee_hours` — свободная функция, нигде в файле не
      используется. Проверить, нужна ли публично.

## 4. Транзакции / блокировки
- [ ] Все `get_*` с `for_update=True` — только внутри транзакции с
      последующим `save`/`commit`. В `correct_hours_entry` rollback
      есть; в `permit_hours_edit` — `commit` руками, но нет
      согласованности по блокировкам с `correct_hours_entry`.
- [ ] `permit_hours_edit`: мутация `event.details` через
      `{**details, ...}` — убедиться, что SQLAlchemy отслеживает
      изменение (`MutableDict` или `flag_modified`).
- [ ] `get_task_for_update` в `create_executor` удерживает блокировку
      на `Task` на всё время создания. Проверить порядок блокировок
      относительно `remove_user_from_task` (дедлок?).

## 5. Безопасность / тенантность
- [ ] `get_user_hourly_rate` принимает `tenant_id` без аннотации —
      добавить `int`.
- [ ] `permit_hours_edit` проверяет `OWNER`, но не проверяет, что
      `event` того же тенанта. Уже сделано через `user.tenant_id` в
      запросе — добавить тест.
- [ ] `correct_hours_entry` запрещает OWNER править чужие часы. Это
      согласовано с ТЗ? В других местах у OWNER больше прав.

## 6. Рефакторинг `require_qualified_roles` (v2) — spec-чеклист
Источник: `CheckRoles_eng.md`.

### 6.1. Данные
- [ ] Таблица `user_qualifications` (§2.1 CheckRoles) с `user_id`,
      `role` (PK-пара), `tenant_id`, `created_at`, индекс
      `ix_user_qualifications_user_tenant`.
- [ ] `User` больше не содержит `qualifications`.
- [ ] Миграция: create → backfill из JSON → drop column → drop тип
      `JSON` из модели (§2.3 CheckRoles).

### 6.2. Типы
- [ ] `UserId`, `TenantId`, `RoleName`, `TaskId`, `UserRolePair`,
      `AssignmentList`, `RoleSet`, `QualificationMap` (§1
      CreateExecutor / §2.2 CheckRoles).
- [ ] `QualificationMap` кодирует инвариант:
      нет ключа → 404; ключ со `set()` → 422; ключ с ролью → ok.

### 6.3. Поведение
- [ ] Один SQL-запрос на вызов (после skip-фильтрации) (§4 CheckRoles).
- [ ] Skip пар из `existing_set` до запроса (§6.3 CheckRoles).
- [ ] Дубликаты коллапсируют на уровне `set` (§6.4 CheckRoles).
- [ ] Детерминизм по `assignments`: первая ошибка — первая пара (§5
      CheckRoles).
- [ ] Нет legacy-ветки, нет JSON (§6.7–6.8 CheckRoles).
- [ ] Тенант-изоляция: `WHERE u.tenant_id = :tenant_id` (§6.1
      CheckRoles).

### 6.4. Контракт ошибок (§5 CheckRoles)
- [ ] `404 "Assignee not found"` — пользователь `(user_id, tenant_id)`
      отсутствует, и пара подлежит валидации.
- [ ] `422 "Role is not in the specialist's qualifications"` —
      пользователь найден, но пара `(user_id, role)` отсутствует в
      `user_qualifications`.
- [ ] Для одной пары — 404 раньше 422.
- [ ] Порядок ошибок — по `assignments`.
- [ ] Сравнение роли — точное (case-sensitive).

### 6.5. Acceptance Criteria (§7 CheckRoles)
Все 16 сценариев из §7 CheckRoles перенести в тесты без изменений.
Особое внимание: AC #3, #7, #16 (1 SQL-запрос), AC #4 (legacy больше
не прощается), AC #9 (чужой тенант → 404), AC #13–#14 (валидация
только новых пар после удаления).

## 7. Рефакторинг `create_executor` — spec-чеклист
Источник: `CreateExecutor_eng.md`.

- [ ] В `ExecutorRepository` добавлен `get_user_roles_on_task(
      task_id, tenant_id, user_id) -> AssignmentList` (один запрос,
      возвращает `list[tuple[int, str]]`, не `Row`) (§2.1
      CreateExecutor).
- [ ] Создан `QualificationRepository.get_qualified_roles(
      tenant_id, user_ids) -> QualificationMap` — один запрос,
      пустой вход → `{}`, найденный пользователь без квалификаций
      → `set()` (§2.2 CreateExecutor).
- [ ] `require_qualified_roles` — синхронная, без `AsyncSession`
      (§3 CreateExecutor). Докстринг описывает контракт ошибок и
      детерминизм.
- [ ] Сервис получает `self.qualification_repo = QualificationRepository(
      session)` в конструкторе.
- [ ] `create_executor` не трогает `db_session` вообще (§4
      CreateExecutor).
- [ ] Порядок вызовов в `create_executor`:
      `get_task_for_update` → `get_by_login` → `get_by_task_and_user`
      (per role) → `_has_assignment_version_conflict` →
      `get_user_roles_on_task` → `get_qualified_roles` →
      `require_qualified_roles` → реактивация или создание.
- [ ] Реактивация: **не мутировать `existing` до успешной
      валидации** (§6.9 CreateExecutor).
- [ ] Реактивация: убрать мёртвую проверку
      `existing.role_in_task != dto.role_in_task` (§6.5 CreateExecutor).
- [ ] Не вводить 409 на «same user, different role» — multi-role
      per task намеренно разрешён (§6.6 CreateExecutor).
- [ ] Не возвращать `user.qualifications` — только через
      `QualificationRepository` (§6.7 CreateExecutor).

## 8. Тесты — расширенный список

### 8.1. `ExecutorService` (общие)
- [ ] Реактивация soft-deleted (TODO #8) — без дубля, сохраняет
      `hourly_rate`, пишет `reassigned` в `TaskActivity`.
- [ ] `correct_hours_entry` без `edit_allowed` → 403.
- [ ] `correct_hours_entry` с расхождением `assignment_id` → 404.
- [ ] `correct_hours_entry` с `hours > 24` при `local_started_at` → 422.
- [ ] `change_hours_to_task` для `removed=True` или чужого
      `assignment_id` — зафиксировать `None`-поведение или 404.
- [ ] `_has_assignment_version_conflict` для `removed=True` — версия
      игнорируется (подтвердить намеренность).
- [ ] `get_user_hourly_rate` при двух назначениях одной роли.
- [ ] Тенант-изоляция: `permit_hours_edit` / `correct_hours_entry`
      из другого `tenant_id` → 404.

### 8.2. Чистый `require_qualified_roles` (без БД)
- [ ] Все 16 AC из §7 CheckRoles — синтетический `QualificationMap`.
- [ ] 404 раньше 422 для одной пары.
- [ ] Детерминизм: пары проверяются в порядке `assignments`.
- [ ] `assignments=[]` → no-op.
- [ ] Все пары в `existing` → no-op.

### 8.3. `QualificationRepository.get_qualified_roles`
- [ ] Пустой `user_ids` → `{}` без SQL.
- [ ] Пользователь с нулём квалификаций → ключ со `set()`.
- [ ] Пользователь другого тенанта отсутствует в ответе.
- [ ] Один запрос независимо от числа пользователей (spy на
      `session.execute`).
- [ ] Возвращает `dict[int, set[str]]`, не `Row`.

### 8.4. `ExecutorRepository.get_user_roles_on_task`
- [ ] Возвращает `AssignmentList`, не `Row`.
- [ ] Пустой список для пользователя без строк.
- [ ] Учитывает soft-deleted (исторические роли) — по контракту
      «active and historical».

### 8.5. `create_executor` после рефакторинга
- [ ] Spy: `create_executor` **не** вызывает `session.execute`
      напрямую.
- [ ] Spy: ровно **один** запрос в `QualificationRepository` и
      ровно **один** в `ExecutorRepository.get_user_roles_on_task`
      независимо от числа ролей.
- [ ] Реактивация с валидной ролью → success, `removed=False`.
- [ ] Реактивация с невалидной ролью → 422 **до** мутации
      `existing` (проверить, что `existing.removed is True` в БД
      после исключения).
- [ ] Новый пользователь вне тенанта → 404.
- [ ] Мульти-роль (same user, different role) → success, не 409.

### 8.6. Модель и миграция
- [ ] Grep-тест в CI: `user.qualifications` нигде не используется.
- [ ] Миграция: backfill JSON → `user_qualifications`, drop column.
- [ ] `mypy --strict` и `pyright` — 0 ошибок, в т.ч. на тестах
      (моки `AsyncSession` типизированы через `AsyncMock` + `cast`).

## 9. Definition of Done (по PR-скоупам)

### PR-A — «Нейминг и корректность `correct_hours_entry`»
- [ ] TODO #1–#7 закрыты.
- [ ] Тесты 8.1 (все пункты, кроме реактивации).
- [ ] `TaskActivityKind` введён.
- [ ] README: стратегии ставки и плановых часов.
- [ ] Нет магических чисел/строк в сервисе.

### PR-B — «`require_qualified_roles` v2 + миграция»
- [ ] TODO #9–#13 закрыты.
- [ ] Тесты 8.2, 8.3, 8.6.
- [ ] Миграция обратима (down: JSON-колонка → backfill из таблицы →
      drop таблицы).
- [ ] Grep-тест на отсутствие `qualifications` в коде.

### PR-C — «Развязка `create_executor`»
- [ ] TODO #14–#18 закрыты.
- [ ] `QualificationRepository` создан, инжектится в сервис.
- [ ] `require_qualified_roles` — синхронная, без `AsyncSession`.
- [ ] Тесты 8.4, 8.5.
- [ ] `create_executor` не содержит `db_session`.

### PR-D — «Реактивация и реассайн»
- [ ] TODO #8 закрыт: `_reactivate_assignment(...)` вынесен.
- [ ] Согласованы `hourly_rate`, `assigned_by`, `remove_reason` между
      `create_executor`, `reassign_user_to_task`,
      `remove_user_from_task`.
- [ ] `require_qualified_roles` вызывается и в `reassign_user_to_task`.
- [ ] Тесты на реактивацию (8.1, последний блок + 8.5).

### Общее для всех PR
- [ ] `mypy --strict` и `pyright` — 0 ошибок.
- [ ] Все публичные методы имеют docstring с указанием, кидают ли
      `HTTPException` и какие коды.
- [ ] Ни один сервис не обращается к `db_session` напрямую (grep-тест
      в CI).
- [ ] Валидаторы — чистые функции (нет `AsyncSession` в сигнатуре).