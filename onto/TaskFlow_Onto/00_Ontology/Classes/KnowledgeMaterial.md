---
type: Class
name: KnowledgeMaterial
description: "Материал базы знаний проекта с автором и состоянием архивации"
parent: ""
properties:
  - id
  - tenant_id
  - project_id
  - author_id
  - title
  - content
  - is_archived
  - created_at
  - updated_at
relations:
  - belongs_to: "[[Tenant]]"
  - belongs_to: "[[Project]]"
  - authored_by: "[[User]]"
  - has_many: "[[KnowledgeQuestion]]"
  - has_many: "[[KnowledgeNeed]]"
  - has_many: "[[ActivityEvent]]"
---
