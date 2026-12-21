# Типы уведомлений TaskFlow

`notifications.notification_type` — строковый тип уведомления. Список ниже —
единый реестр значений для backend, API и интерфейса. Значения хранятся без
CHECK-ограничения в БД.

| Тип | Получатель | Назначение | Payload |
| --- | --- | --- | --- |
| `budget_overrun` | OWNER проекта | Суммарный план задач превысил финансовый бюджет проекта | `planned_budget`, `project_budget`, `overrun` |
| `task_deadline` | OWNER проекта | Срок задачи требует внимания из-за дедлайна проекта или плана часов | `task_id`, `alert_type`, `old_deadline`, `recommended_deadline` |
| `work_overtime` | OWNER проекта | В проекте обнаружена положительная переработка за местный день одной задачи и назначения | `work_date`, `hours`, `cost`, `task_ids` |

Общие статусы: `open`, `resolved`, `cancelled`. `view_at` отмечает прочтение,
`sent_at` — передачу уведомления в канал отправки, `resolved_at` — закрытие
условия уведомления. Запись уведомления сохраняется после прочтения и решения.
API владельца: `GET /v1/notifications` и `POST /v1/notifications/{id}/read`.
