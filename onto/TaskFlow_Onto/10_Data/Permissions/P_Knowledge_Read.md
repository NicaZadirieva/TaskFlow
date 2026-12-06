---
type: Permission
id: P_Knowledge_Read
action: read
resource: "[[KnowledgeMaterial]]"
scope: project
condition: "project_access = true AND tenant_id = current_user.tenant_id AND (is_archived = false OR role = OWNER OR user = author)"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
description: "Читать материалы базы знаний в доступном проекте; архивные материалы доступны их автору и OWNER"
---
