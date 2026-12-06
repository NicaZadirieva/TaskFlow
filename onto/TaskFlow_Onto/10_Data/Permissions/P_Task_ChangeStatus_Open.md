---
type: Permission
id: P_Task_ChangeStatus_Open
action: change_status
resource: "[[Task]]"
scope: task
condition: "role IN [OWNER, TEAM] AND task_access = true AND current_status = OPEN AND version = current_version AND target_status IN [IN_PROGRESS, DONE, BACKLOG]"
effect: allow
roles:
  - "[[OWNER]]"
  - "[[TEAM]]"
related_permissions:
  - "[[P_Task_Read_Assigned]]"
  - "[[P_Task_Read_Client]]"
  - "[[P_Task_Update_Full]]"
description: "Перевести доступную задачу из OPEN в IN_PROGRESS, DONE или BACKLOG; передать status и текущую version; переход записывается в историю; иначе 409"
---
