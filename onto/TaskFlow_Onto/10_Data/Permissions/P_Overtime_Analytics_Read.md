---
type: Permission
id: P_Overtime_Analytics_Read
action: read_analytics
resource: "[[OvertimeSummary]]"
scope: project
condition: "role = OWNER AND project_access = true AND summary.project_id = project.id"
effect: allow
roles:
  - "[[OWNER]]"
description: "Читать стоимость переработок активных исполнителей и количество назначений с переработкой по участнику команды"
---
