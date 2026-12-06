---
type: Permission
id: P_Executor_Assign
action: assign
resource: "[[Executor]]"
scope: task
condition: "role = OWNER AND project_access = true AND task_saved = true AND target_user.active = true AND target_user.role != CLIENT AND pair(user, role_in_task) NOT EXISTS AND role_in_task IN target_user.qualifications"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Invitation_Create]]"
  - "[[P_Executor_Remove]]"
  - "[[P_Executor_Reassign]]"
  - "[[P_Rate_Manage]]"
description: "Назначить активного участника организации на сохранённую задачу с ролью из его квалификации; нового пользователя — через приглашение по email"
---
