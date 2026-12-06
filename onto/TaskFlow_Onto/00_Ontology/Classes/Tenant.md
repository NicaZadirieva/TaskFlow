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
  - unique_user_email_within_tenant
relations:
  - has_many: "[[User]]"
  - has_many: "[[Project]]"
  - has_many: "[[Task]]"
  - has_many: "[[GithubLabel]]"
  - has_many: "[[Invitation]]"
---
