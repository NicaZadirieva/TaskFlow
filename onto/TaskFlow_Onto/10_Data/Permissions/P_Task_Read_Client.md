---
type: Permission
id: P_Task_Read_Client
action: read
resource: "[[Task]]"
scope: assigned_project
condition: "status != BACKLOG"
effect: allow
roles:
  - "[[CLIENT]]"
---
