---
type: Class
name: KnowledgeNeed
description: "Личная потребность исполнителя по задаче, открываемая и закрываемая им"
parent: ""
properties:
  - id
  - tenant_id
  - task_id
  - material_id
  - user_id
  - text
  - is_open
  - created_at
  - updated_at
relations:
  - belongs_to: "[[Task]]"
  - relates_to: "[[KnowledgeMaterial]]"
  - created_by: "[[User]]"
  - has_many: "[[ActivityEvent]]"
---
