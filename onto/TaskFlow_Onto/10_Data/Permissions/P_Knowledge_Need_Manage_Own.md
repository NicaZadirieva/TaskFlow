---
type: Permission
id: P_Knowledge_Need_Manage_Own
action: manage_own
resource: "[[KnowledgeNeed]]"
scope: task
condition: "role = TEAM AND user = current_user AND active_assignment_exists(task, current_user) = true AND task_access = true"
effect: allow
roles:
  - "[[TEAM]]"
description: "Исполнитель открывает и закрывает собственные потребности по доступной задаче"
---
