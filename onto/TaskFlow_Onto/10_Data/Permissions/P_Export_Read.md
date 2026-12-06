---
type: Permission
id: P_Export_Read
action: export
resource: "[[Task]]"
scope: visible_task_query
condition: "same_filters_and_access_rules_as_task_list AND current_page_only AND tenant_id = current_user.tenant_id"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
description: "Экспортировать текущую страницу видимых задач в CSV или Excel с применением фильтров, сортировки и пагинации; скрытые поля роли не экспортируются"
---
