---
type: Role
name: TEAM
role_type: access_role
description: Член команды
has_permission:
  - "[[P_Project_Read_AssignedTask]]"
  - "[[P_Task_Read_Assigned]]"
  - "[[P_Task_ChangeStatus_Open]]"
  - "[[P_Comment_Create]]"
related_user_type: "[[10_Data/UserTypes/Team|Team]]"
---
