---
type: Permission
id: P_Task_Read_Client
action: read
resource: "[[Task]]"
scope: assigned_project
condition: "project.client_id = current_user.id AND project.tenant_id = current_user.tenant_id AND task.tenant_id = current_user.tenant_id AND status != BACKLOG"
effect: allow
roles:
  - "[[CLIENT]]"
related_permissions:
  - "[[P_Project_Read_Assigned]]"
description: "Читать только задачи проекта, назначенного текущему CLIENT в его тенанте; задачи BACKLOG скрыты, включая прямой запрос"
---
