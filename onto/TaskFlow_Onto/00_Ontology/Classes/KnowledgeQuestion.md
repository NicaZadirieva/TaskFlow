---
type: Class
name: KnowledgeQuestion
description: "Вопрос пользователя, относящийся к материалу базы знаний"
parent: ""
properties:
  - id
  - material_id
  - author_id
  - text
  - status
  - created_at
  - resolved_at
relations:
  - belongs_to: "[[KnowledgeMaterial]]"
  - authored_by: "[[User]]"
  - has_many: "[[KnowledgeAnswer]]"
  - has_many: "[[ActivityEvent]]"
---
