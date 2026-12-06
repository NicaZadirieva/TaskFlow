---
type: Class
name: UserType
description: "Категория пользователя приложения, например TEAM или CLIENT; может определять базовые ограничения, но не заменяет роль доступа"
parent: ""
properties:
  - name
  - description
  - default_role
  - is_assignable
  - can_be_invited
  - tenant_scoped
relations:
  - has_default_role: "[[Role]]"
---
