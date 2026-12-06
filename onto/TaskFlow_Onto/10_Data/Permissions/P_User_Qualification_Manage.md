---
type: Permission
id: P_User_Qualification_Manage
action: manage_qualification
resource: "[[Qualification]]"
scope: tenant
condition: "role = OWNER AND user.tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
description: "Задавать и изменять уровень пользователя для каждой рабочей роли; подбор использует квалификацию роли назначения"
---
