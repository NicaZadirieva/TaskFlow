---
type: Role
name: CLIENT
role_type: access_role
description: Заказчик
has_permission:
  - "[[P_Project_Read_Assigned]]"
  - "[[P_Task_Read_Client]]"
  - "[[P_Comment_Create]]"
  - "[[P_Knowledge_Read]]"
  - "[[P_Knowledge_Question_Create]]"
  - "[[P_Knowledge_Answer_Create]]"
  - "[[P_Knowledge_History_Read]]"
  - "[[P_Knowledge_Read]]"
related_user_type: "[[Client]]"
---
