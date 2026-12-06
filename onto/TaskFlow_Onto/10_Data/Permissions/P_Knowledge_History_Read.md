---
type: Permission
id: P_Knowledge_History_Read
action: read_history
resource: "[[ActivityEvent]]"
scope: project
condition: "project_access = true AND event.tenant_id = current_user.tenant_id AND event_type IN knowledge_event_types"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
  - "[[CLIENT]]"
description: "Читать хронологию событий знаний проекта в пределах доступа пользователя; лента истории отличается от списка непрочитанных уведомлений"
---
