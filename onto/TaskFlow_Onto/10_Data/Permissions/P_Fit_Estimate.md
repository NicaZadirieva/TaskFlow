---
type: Permission
id: P_Fit_Estimate
action: fit_estimate
resource: "[[Task]]"
scope: project
condition: "role = OWNER AND task_access = true AND each_required_work_role_has_requested_count_of_new_unique_qualified_users AND sufficient_remaining_hours"
effect: allow
roles:
  - "[[OWNER]]"
description: "Подобрать исполнителей по квалификациям и role_requirements, сохраняя существующие назначения; если не хватает подходящих людей или часов, вернуть 422"
---
