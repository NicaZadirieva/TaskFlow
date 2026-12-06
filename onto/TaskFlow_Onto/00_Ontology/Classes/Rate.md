---
type: Class
name: Rate
description: "Ставка пользователя в проекте для конкретной рабочей роли"
parent: ""
properties:
  - id
  - tenant_id
  - project_id
  - user_id
  - work_role
  - hourly_rate
  - updated_at
relations:
  - belongs_to: "[[Project]]"
  - belongs_to: "[[Tenant]]"
  - belongs_to: "[[User]]"
  - has_work_role: "[[WorkRole]]"
---
