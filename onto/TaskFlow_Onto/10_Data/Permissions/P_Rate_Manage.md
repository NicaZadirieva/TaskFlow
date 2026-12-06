---
type: Permission
id: P_Rate_Manage
action: manage_rates
resource: "[[Rate]]"
scope: project
condition: "role = OWNER AND project_access = true AND (project_started = false OR target_user_has_active_assignment = false OR rate_values_unchanged = true)"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Project_Read_Tenant]]"
  - "[[P_Executor_Assign]]"
description: "Добавлять, изменять и удалять проектные ставки участников и ролей; в начавшемся проекте защищённые ставки пользователей с активным назначением менять нельзя — 409"
---
