---
type: Class
name: ActivityEvent
description: "Аудитное событие проекта: действие, автор и время с привязкой к затронутому объекту"
parent: ""
properties:
  - id
  - tenant_id
  - project_id
  - actor_id
  - event_type
  - occurred_at
  - entity_type
  - entity_id
  - payload
relations:
  - belongs_to: "[[Tenant]]"
  - belongs_to: "[[Project]]"
  - performed_by: "[[User]]"
  - concerns_task: "[[Task]]"
  - concerns_knowledge: "[[KnowledgeMaterial]] | [[KnowledgeQuestion]] | [[KnowledgeNeed]]"
  - concerns_assignment: "[[Executor]]"
---
