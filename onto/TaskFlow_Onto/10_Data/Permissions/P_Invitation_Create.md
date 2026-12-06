---
type: Permission
id: P_Invitation_Create
action: invite
resource: "[[Invitation]]"
scope: task
condition: "role = OWNER AND project_access = true AND task_saved = true AND target_email_valid = true AND NOT (target_is_inactive_same_org = true) AND NOT (target_is_client_same_org = true) AND (target_is_active_same_org = true OR smtp_configured = true)"
effect: allow
roles:
  - "[[OWNER]]"
related_permissions:
  - "[[P_Executor_Assign]]"
  - "[[P_Invitation_Accept]]"
description: "Создать приглашение исполнителя на сохранённую задачу: активный участник организации назначается сразу, новый пользователь получает письмо со ссылкой"
---
