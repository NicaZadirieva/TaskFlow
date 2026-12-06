---
type: Class
name: Executor
description: "Назначение пользователя на задачу с ролью в задаче, часами, ставкой и историей"
parent: ""
properties:
  - id
  - tenant_id
  - user
  - task
  - role_in_task
  - assigned_at
  - assigned_by
  - is_active
  - hours
  - planned
  - hourly_rate
  - version
  - removed
  - remove_reason
  - reassigned_reason
  - work_schedule_override
  - overtime_hours
  - overtime_cost
  - work_role
relations:
  - has_user: "[[User]]"
  - has_task: "[[Task]]"
  - has_role_in_task: "[[WorkRole]]"
  - assigned_by: "[[User]]"
  - overrides_schedule: "[[WorkSchedule]]"
  - has_many: "[[PlannedHoursReview]]"
  - has_many: "[[PlannedHoursReview]]"
---
