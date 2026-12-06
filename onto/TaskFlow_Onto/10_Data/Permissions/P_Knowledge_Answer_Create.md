---
type: Permission
id: P_Knowledge_Answer_Create
action: create
resource: "[[KnowledgeAnswer]]"
scope: project
condition: "active_user AND project_access = true AND question.material.is_archived = false AND tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
description: "Ответить на вопрос в доступном проекте"
---
