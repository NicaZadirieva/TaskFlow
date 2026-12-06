---
type: Permission
id: P_Knowledge_Delete
action: delete
resource: "[[KnowledgeMaterial]]"
scope: project
condition: "(user = material.author OR role = OWNER) AND project_access = true AND ui_confirmation = true"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Knowledge_Archive]]"
  - "[[P_Knowledge_Restore]]"
description: "Безвозвратно удалить материал базы знаний вместе с вопросами, ответами и связанными потребностями; требуется подтверждение в интерфейсе"
---
