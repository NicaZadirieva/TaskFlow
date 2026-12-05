# GLOSSARY

Термины, используемые в папке `executor`.
Определения даны только в объёме контракта; продуктовые детали,
выходящие за scope (SMTP, аналитика, экспорт, авторизация), сюда не
входят.

---

## Assignment (Назначение)

Запись `Executor`, связывающая `User` и `Task` через `role_in_task`.
Один специалист может иметь **несколько** assignment'ов на одной
задаче — по одному на каждую роль. В API идентифицируется полем
`id` (в запросах на изменение — `assignment_id`).

- Может быть активным (`is_active=True`, `removed=False`),
  снятым (`removed=True`) и возвращённым (`reassign`).
- Хранит собственные `hours`, `planned`, `hourly_rate`, `version`,
  `assigned_at`.
- Снятие не удаляет запись и не обнуляет часы/ставку (исторический
  вклад сохраняется).

Синонимы в README: «исполнитель», «строка ролей и ставок».

---

## assignment_id

`Executor.id`. Передаётся в `remove`, `reassign`, `work-schedule` и
в `OwnerChangeAssigneeHoursRequest.id`.

Правило: если у специалиста на задаче **одна** роль — можно
опустить; если **несколько** — обязателен, иначе backend вернёт `422`.

---

## role_in_task

Строковый код роли специалиста на задаче (`Backend`, `QA`, `PM`,
`REVIEWER`, …). Длина 1..15 символов.

- Используется как второе измерение уникальности пары вместе с
  `user_id`: повторное назначение той же пары `(task_id, user_id,
  role_in_task)` запрещено.
- Должен входить в квалификацию пользователя, если квалификация
  задана (см. Qualification).
- Каждая роль имеет **свои** `planned`, `hours`, `hourly_rate` и
  историю снятия/возврата.

---

## Qualification (Квалификация)

Уровень пользователя по рабочей роли, например `Backend: 4`,
`QA: 2` (README «Квалификация по рабочим ролям»). В контракте
используется как валидатор поля `role_in_task` при создании
assignment'а. Сама сущность квалификации в DTO исполнителя не
передаётся — только проверяется на входе.

---

## hours

Фактические часы, отработанные специалистом по данному assignment'у
(по данной роли). Тип — `Decimal`, в JSON/ответах отдаётся
десятичной строкой.

- `AddHoursToExecutorRequest.today_hours_to_add` — **инкремент**
  (сколько добавить);
- `CorrectHoursEntryRequest.hours` — **полная замена** значения;
- `OwnerChangeAssigneeHoursRequest.hours` — полная замена значения
  OWNER'ом;
- в `ExecutorOut.hours` — текущее значение.

Ограничения: `>= 0`; при `local_started_at != None` — не больше 24
за одну запись (валидатор `validate_local_duration`); в
`CorrectHoursEntryRequest` дополнительно `Numeric(6,2)`
(`max_digits=6`, `decimal_places=2`).

---

## planned

Плановые часы по assignment'у (по роли). Также `Decimal`.
Участвует в сценарии «Согласование плановых часов» (README):
исполнитель может оспорить `planned`, OWNER принимает или
инициирует встречу. В контракте:

- `CreateExecutorRequest.planned` — при создании;
- `OwnerChangeAssigneeHoursRequest.planned` — правка OWNER'ом
  (`None` — не менять);
- `ExecutorOut.planned` — чтение.

---

## hourly_rate (ставка)

Ставка в валюте за час. Тип — `int`.

Фиксируется **на момент назначения** и хранится в assignment'е, а не
подтягивается «на лету» из `User.hourly_rate`. Это позволяет:

- сохранять исторические ставки для снятых/неактивных
  assignment'ов;
- корректно считать стоимость проекта, если ставка позже изменилась.

Источники ставки при создании (по убыванию приоритета):

1. `CreateExecutorRequest.hourly_rate`, если задан явно;
2. проектная ставка для пары `(user, role)`;
3. `User.hourly_rate` (default).

При изменении проектной ставки backend обновляет её в активных
назначениях соответствующего `(user, role)` и пересчитывает
стоимость. При удалении проектной ставки применяется
`User.hourly_rate`; снятые/неактивные назначения сохраняют
историческое значение. `reassign` сохраняет историческую ставку.

---

## version

Поле оптимистичной блокировки (`int`). Сверяется клиентом при
изменениях; при несовпадении backend возвращает `409`. Начинается
с `1` при создании.

---

## removed / is_active

Две связанные характеристики assignment'а:

- `removed` — soft-delete. `True` после `remove`; `False` после
  `reassign`. Запись при этом **не** удаляется.
- `is_active` — «назначение действует прямо сейчас». Семантика:
  `is_active=False` при `removed=True`; после `reassign` — снова
  `True`.

Инвариант контракта: `removed=True ⇒ is_active=False`.

---

## remove_reason / reassigned_reason

Свободные строки — причина снятия и причина возврата
соответственно. Пишутся в историю назначений (README «Страница
задачи и история»). В DTO — `str | None`.

---

## task_id

`Task.id`. Используется во всех DTO для привязки assignment'а к
задаче. Доступ проверяется по правилам роли, а для `CLIENT`
дополнительно исключаются задачи со статусом `BACKLOG`.

---

## user_id

`User.id`. В assignment'е — это специалист, назначенный на задачу.
Логин/e-mail/имя лежат в `User`, а не в `Executor`, и в DTO
вкладываются как `login`, `email`, `user_name` (в `ExecutorOut` —
`name` и `login` через alias'ы).

---

## tenant_id

`Tenant.id`. Изоляция данных между организациями. Все запросы и
ответы ограничены текущим тенантом пользователя. Наличие
`tenant_id` в `TaskShortOut`/`ExecutorOut` — не для переопределения
на клиенте, а для отладки/сверки.

---

## TaskStatus

`Enum` статусов задачи: `OPEN`, `BACKLOG`, `IN_PROGRESS`, `DONE`.
Из него выводится:

- видимость для `CLIENT` (`BACKLOG` скрыт);
- правила удаления исполнителя из проекта (нельзя, если в проекте
  есть задачи со статусом `IN_PROGRESS`/`DONE`, включая
  исторические);
- правила перехода статусов через `PATCH /v1/task/{id}/status`
  (см. README «Страница задачи и история»).

---

## TaskPriority

`Enum` приоритетов: `LOW`, `MEDIUM` (по умолчанию), `HIGH`,
`CRITICAL`. В контракте исполнителя нужен только как вложенное
поле `TaskShortOut.priority` (для отображения карточки задачи).

---

## TagShortOut / GithubLabel

Метка задачи (`GithubLabel`), связь `M:M` с `Task` через
`task_github_label`. У метки есть `tenant_id`, `name`, `created_at`;
в `TaskShortOut` отдаются `id`, `tenant_id`, `name`,
`description`. Нужны в контракте только как часть вложенной
краткой задачи; собственных операций над тегами здесь нет.

---

## TaskShortOut

Урезанное представление задачи, вкладываемое в `ExecutorOut`.
Содержит только поля, необходимые для отображения карточки
исполнителя: `id`, `tenant_id`, `project_id`, `title`,
`description`, `status`, `priority`, `due_date`,
`estimated_hours`, `actual_hours`, `created_by`, `created_at`,
`tags`. Не заменяет полный `TaskOut`.

---

## ExecutorOut

Полное представление assignment'а для списков и карточки.
Включает:

- `id` — assignment_id;
- `user_id`, `task_id`, `tenant_id`;
- `role_in_task`, `assigned_at`;
- `is_active`, `removed`, `remove_reason`,
  `reassigned_reason`;
- `hours`, `planned`, `hourly_rate` (по конкретной роли);
- `version`;
- `name`, `login` (из связанного `User` через alias'ы);
- `work_schedule` / `effective_work_schedule`;
- вложенный `task: TaskShortOut`.

---

## ExecutorListOut

Обёртка над списком `ExecutorOut` — единый формат для ответов с
пагинацией: `{ "items": [...] }`.

---

## work_schedule / effective_work_schedule

`WorkSchedule` из `app/overtime/schema.py`.

- `work_schedule` — переопределение рабочего расписания **на
  уровне assignment'а**. Может быть `None`.
- `effective_work_schedule` — итоговое расписание с учётом профиля
  пользователя и переопределения в assignment'е. Используется
  фронтом для подсветки переработок (README «Рабочие часы и
  переработки»).

В контракте `effective_work_schedule` всегда присутствует в ответе
(через `default_factory=WorkSchedule`), даже если `work_schedule`
равен `None`.

---

## local_started_at

`NaiveDatetime | None`. Локальное (без tz) время начала работы в
записи о часах. Если `None` — запись трактуется как legacy-запись
«просто длительность» без привязки к интервалу. Если задан —
валидируется верхняя граница `today_hours_to_add <= 24`.

---

## Инкремент vs полная замена

Два способа менять `hours` в контракте:

- **инкремент** — `AddHoursToExecutorRequest.today_hours_to_add`:
  прибавляет значение к текущим часам, удобен для трекинга работы
  по ходу дня;
- **полная замена** — `CorrectHoursEntryRequest.hours` и
  `OwnerChangeAssigneeHoursRequest.hours`: устанавливает новое
  значение, удобно для правок OWNER'ом и корректировок.

---

## 409 / 422 (в контракте исполнителя)

- `409` — конфликт состояния: устаревшая `version`,
  дублирование пары `(user, role)`, попытка удалить исполнителя
  из проекта, в котором есть `IN_PROGRESS`/`DONE`.
- `422` — ошибка валидации: `role_in_task` не из квалификации,
  `today_hours_to_add > 24` при заданном `local_started_at`,
  превышение `Numeric(6,2)`, несколько ролей без `assignment_id`.