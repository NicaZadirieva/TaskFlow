---
type: Class
name: OvertimeSummary
description: "Аналитическая сводка переработок по активным исполнителям проекта и назначениям"
parent: ""
properties:
  - user_id
  - project_id
  - assignment_id
  - overtime_hours
  - overtime_cost
  - calculated_at
relations:
  - summarizes: "[[Executor]]"
  - for_user: "[[User]]"
  - for_project: "[[Project]]"
---
