---
type: Permission
id: P_Project_Create
action: create
resource: "[[Project]]"
scope: tenant
condition: "role = OWNER AND mode != mock AND budget_hours >= 0 AND deadline_timezone_free = true AND (client_id IS NULL OR client.role = CLIENT AND client.tenant_id = current_user.tenant_id AND client.active = true)"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Project_Read_Tenant]]"
  - "[[P_Task_Create]]"
description: "Создать проект в текущем тенанте с необязательным активным CLIENT, описанием, неотрицательным бюджетом часов и deadline без часового пояса"
---
