---
type: Class
name: Role
description: "Роль доступа пользователя либо рабочая роль исполнителя; эти виды ролей различаются по role_type"
parent: ""
properties:
  - name
  - role_type
  - description
  - permissions
relations:
  - grants: "[[Permission]]"
---
