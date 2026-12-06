---
type: Class
name: WorkSchedule
description: "Базовый рабочий график пользователя или переопределение графика для назначения"
parent: ""
properties:
  - id
  - tenant_id
  - user_id
  - assignment_id
  - local_start_time
  - local_end_time
  - daily_hours
  - timezone
relations:
  - belongs_to: "[[Tenant]]"
  - belongs_to: "[[User]]"
  - overrides_assignment: "[[Executor]]"
---
