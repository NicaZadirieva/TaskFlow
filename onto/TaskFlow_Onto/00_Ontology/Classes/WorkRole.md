---
type: Class
name: WorkRole
description: "Рабочая специализация исполнителя, например Backend, QA, PM или REVIEWER; не является ролью доступа"
parent: "[[Role]]"
properties:
  - name
  - tenant_id
relations:
  - qualifies: "[[Qualification]]"
  - used_in: "[[Executor]]"
  - priced_by: "[[Rate]]"
---
