---
type: Class
name: RoleAssignment
description: "Назначение роли пользователю в определённой области: tenant, project или task"
parent: ""
properties:
  - user
  - role
  - scope_type
  - scope_id
  - assigned_at
  - assigned_by
  - is_active
relations:
  - has_user: "[[User]]"
  - has_role: "[[Role]]"
  - scoped_to: "[[Tenant]] | [[Project]] | [[Task]]"
---
