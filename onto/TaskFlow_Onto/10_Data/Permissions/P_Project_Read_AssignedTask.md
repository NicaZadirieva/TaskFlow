---
type: Permission
id: P_Project_Read_AssignedTask
action: read
resource: "[[Project]]"
scope: assigned_task_project
condition: "role = TEAM AND project.tenant_id = current_user.tenant_id AND EXISTS task IN project.tasks WHERE active_assignment_exists(task, current_user) = true"
effect: allow
roles:
  - "[[TEAM]]"
related_permissions:
  - "[[P_Task_Read_Assigned]]"
  - "[[P_Task_ChangeStatus_Open]]"
  - "[[P_Comment_Create]]"
description: "Читать проект, в котором у TEAM есть активное назначение хотя бы на одну задачу; сводки и прогресс — только по видимым задачам"
---
