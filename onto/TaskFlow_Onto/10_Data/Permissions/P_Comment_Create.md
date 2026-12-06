---
type: Permission
id: P_Comment_Create
action: create
resource: "[[Comment]]"
scope: task
condition: "active_user AND has_task_access AND text_length BETWEEN 1 AND 10000 AND text_not_whitespace AND (role != CLIENT OR task.status != BACKLOG)"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
related_permissions:
  - "[[P_Task_Read_Assigned]]"
  - "[[P_Task_Read_Client]]"
description: "Добавить комментарий к доступной задаче; текст 1–10000 символов, пробельные запрещены"
---
