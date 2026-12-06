---
type: Class
name: Comment
description: "Комментарий активного пользователя к задаче с доступом"
parent: ""
properties:
  - id
  - task_id
  - author_id
  - text
  - created_at
relations:
  - belongs_to: "[[Task]]"
  - authored_by: "[[User]]"
---
