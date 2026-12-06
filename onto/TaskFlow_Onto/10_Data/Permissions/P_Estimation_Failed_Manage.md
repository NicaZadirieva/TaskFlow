---
type: Permission
id: P_Estimation_Failed_Manage
action: manage_estimation_failed
resource: "[[Task]]"
scope: task
condition: "role = OWNER AND task_access = true AND task.tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
description: "Устанавливать и снимать признак неудачной оценки; изменения попадают в историю, повторы не дублируют событие"
---
