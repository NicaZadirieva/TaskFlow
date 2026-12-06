---
type: Permission
id: P_Planned_Hours_Decide
action: decide
resource: "[[PlannedHoursReview]]"
scope: project
condition: "role = OWNER AND project_access = true AND review.status = pending"
effect: allow
roles:
  - "[[OWNER]]"
description: "Принять предложенные плановые часы или отметить необходимость совместной встречи; до решения видны изменения часов и стоимости проекта"
---
