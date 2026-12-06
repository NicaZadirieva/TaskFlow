---
type: Permission
id: P_Project_Read_Tenant
action: read
resource: "[[Project]]"
scope: tenant
condition: "role = OWNER AND project.tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Rate_Manage]]"
  - "[[P_Executor_Assign]]"
  - "[[P_Task_Create]]"
  - "[[P_Project_Create]]"
description: "Читать проекты текущего тенанта; сводки и прогресс считаются только по видимым задачам"
---
