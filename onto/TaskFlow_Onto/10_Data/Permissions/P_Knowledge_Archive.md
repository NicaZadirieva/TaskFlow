---
type: Permission
id: P_Knowledge_Archive
action: archive
resource: "[[KnowledgeMaterial]]"
scope: project
condition: "(user = material.author OR role = OWNER) AND project_access = true AND tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
related_permissions:
  - "[[P_Knowledge_Restore]]"
  - "[[P_Knowledge_Delete]]"
description: "Архивировать доступный материал; запись и история сохраняются"
---
