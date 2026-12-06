---
type: Class
name: Tenant
description: "Организация/арендатор: изоляция данных, пользователи, проекты, задачи, метки"
parent: ""
properties:
  - id
  - name
  - slug
  - is_active
  - created_at
relations:
  - has_many: "[[User]]"
  - has_many: "[[Project]]"
  - has_many: "[[Task]]"
  - has_many: "[[GithubLabel]]"
---
