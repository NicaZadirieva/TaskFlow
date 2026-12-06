---
type: Permission
id: P_Knowledge_Restore
action: restore
resource: "[[KnowledgeMaterial]]"
scope: project
condition: "is_archived = true AND (user = material.author OR role = OWNER) AND project_access = true AND tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
related_permissions:
  - "[[P_Knowledge_Archive]]"
description: "Восстановить архивный материал без потери истории"
---
