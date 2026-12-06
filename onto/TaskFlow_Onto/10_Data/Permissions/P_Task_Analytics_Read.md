---
type: Permission
id: P_Task_Analytics_Read
action: read_analytics
resource: "[[TaskAnalytics]]"
scope: visible_tasks
condition: "same_tenant_and_role_visibility_as_task_list AND no_pagination"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
description: "Получать аналитику только по доступным задачам; срочные — незавершённые HIGH/CRITICAL, просроченные — незавершённые с deadline раньше UTC now; завершённые включены в суммы плана и факта"
---
