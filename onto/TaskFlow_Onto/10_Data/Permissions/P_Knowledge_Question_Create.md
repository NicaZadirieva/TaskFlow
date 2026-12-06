---
type: Permission
id: P_Knowledge_Question_Create
action: create
resource: "[[KnowledgeQuestion]]"
scope: project
condition: "active_user AND project_access = true AND material.is_archived = false AND tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
description: "Задать вопрос по доступному неархивному материалу"
---
