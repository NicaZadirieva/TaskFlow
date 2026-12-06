---
type: Permission
id: P_Executor_Remove
action: remove
resource: "[[Executor]]"
scope: task
condition: "role = OWNER AND project_access = true AND assignment_exists = true AND (assignment_count = 1 OR assignment_id IS NOT NULL)"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Executor_Assign]]"
  - "[[P_Executor_Reassign]]"
  - "[[P_Rate_Manage]]"
description: "Снять исполнителя с задачи; часы и стоимость сохраняются в итогах; при нескольких ролях обязателен assignment_id"
---
