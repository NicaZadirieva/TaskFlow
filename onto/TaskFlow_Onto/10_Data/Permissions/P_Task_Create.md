---
type: Permission
id: P_Task_Create
action: create
resource: "[[Task]]"
scope: project
condition: "role IN [OWNER, TEAM] AND project_access = true AND task.tenant_id = current_user.tenant_id AND (role != TEAM OR active_assignment_exists(project, current_user) = true)"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
description: "Создать задачу в проекте, к которому OWNER имеет доступ или где TEAM имеет активное назначение; CLIENT запрещён"
---
