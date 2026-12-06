---
type: Permission
id: P_Task_Read_Assigned
action: read
resource: "[[Task]]"
scope: assigned_task
condition: "role = TEAM AND active_assignment_exists(task, current_user) = true AND task.tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[TEAM]]"
related_permissions:
  - "[[P_Task_ChangeStatus_Open]]"
  - "[[P_Comment_Create]]"
  - "[[P_Project_Read_AssignedTask]]"
description: "Читать задачу, на которую у TEAM есть активное назначение; снятые назначения доступа не дают"
---
