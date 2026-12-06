---
type: Class
name: Task
description: "Задача проекта: статус, приоритет, теги, исполнители, оценки, часы, дедлайн, история"
parent: ""
properties:
  - id
  - tenant_id
  - project_id
  - title
  - description
  - status
  - priority
  - tags
  - executors
  - estimated_budget
  - actual_budget
  - estimated_hours
  - actual_hours
  - note
  - task_images
  - created_by
  - created_at
  - updated_at
  - due_date
  - deadline
  - version
  - estimation_failed
relations:
  - belongs_to: "[[Project]]"
  - belongs_to: "[[Tenant]]"
  - has_many: "[[Executor]]"
  - has_many: "[[GithubLabel]]"
  - has_many: "[[Comment]]"
  - has_many: "[[ActivityEvent]]"
  - has_many: "[[OvertimeSummary]]"
  - has_many: "[[KnowledgeNeed]]"
---
