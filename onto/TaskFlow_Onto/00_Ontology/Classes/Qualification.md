---
type: Class
name: Qualification
description: "Уровень пользователя по рабочей роли, например Backend: 4, QA: 2"
parent: ""
properties:
  - user
  - work_role
  - level
  - tenant_id
relations:
  - has_user: "[[User]]"
  - has_work_role: "[[WorkRole]]"
---
