---
type: Permission
id: P_Task_Update_Full
action: update
resource: "[[Task]]"
scope: task
condition: "role = OWNER AND task_access = true AND task.tenant_id = current_user.tenant_id AND version = current_version"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Task_Create]]"
  - "[[P_Task_ChangeStatus_Open]]"
  - "[[P_Project_Read_Tenant]]"
description: "Полное редактирование доступной задачи: title, description, priority, tags, оценки, плановые и фактические часы, due_date, deadline, note и другие поля; только OWNER"
---
