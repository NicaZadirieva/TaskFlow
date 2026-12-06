---
type: Class
name: FitEstimateRequest
description: "Запрос подбора исполнителей с необязательным количеством новых уникальных исполнителей по рабочей роли"
parent: ""
properties:
  - task_id
  - role_requirements
  - estimated_budget
  - estimated_hours
relations:
  - selects: "[[User]]"
  - assigns: "[[Executor]]"
  - uses_qualification: "[[Qualification]]"
---
