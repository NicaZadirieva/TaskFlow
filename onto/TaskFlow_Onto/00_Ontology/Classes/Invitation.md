---
type: Class
name: Invitation
description: "Одноразовое приглашение нового исполнителя в tenant и назначение его на задачу"
parent: ""
properties:
  - id
  - tenant_id
  - task_id
  - created_by
  - email
  - role_in_task
  - planned
  - token_sha256
  - expires_at
  - used_at
  - created_at
  - status
relations:
  - belongs_to: "[[Tenant]]"
  - for_task: "[[Task]]"
  - created_by: "[[User]]"
  - accepted_by: "[[User]]"
---
