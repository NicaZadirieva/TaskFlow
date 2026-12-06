---
type: Role
name: CLIENT
role_type: access_role
description: Заказчик
has_permission:
  - "[[P_Project_Read_Assigned]]"
  - "[[P_Task_Read_Client]]"
  - "[[P_Comment_Create]]"
related_user_type: "[[Client]]"
---
