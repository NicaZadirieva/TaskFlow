---
type: Permission
id: P_Executor_Reassign
action: reassign
resource: "[[Executor]]"
scope: task
condition: "role = OWNER AND project_access = true AND assignment_exists = true AND (assignment_count = 1 OR assignment_id IS NOT NULL) AND target_user.active = true AND target_user.role != CLIENT AND pair(target_user, role_in_task) NOT EXISTS"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Executor_Assign]]"
  - "[[P_Executor_Remove]]"
  - "[[P_Rate_Manage]]"
description: "Переназначить исполнителя на задачу; при нескольких ролях обязателен assignment_id; снятый исполнитель сохраняет историческую ставку и роль"
---
