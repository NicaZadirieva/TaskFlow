---
type: Permission
id: P_Project_Read_Assigned
action: read
resource: "[[Project]]"
scope: assigned_project
condition: "role = CLIENT AND project.client_id = current_user.id AND project.tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[CLIENT]]"
related_permissions:
  - "[[P_Task_Read_Client]]"
  - "[[P_Comment_Create]]"
description: "Читать проект, привязанный к текущему заказчику; BACKLOG и связанные с ним данные скрыты"
---
