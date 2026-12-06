---
type: Class
name: TaskAnalytics
description: "Вычисляемая аналитика доступных пользователю задач без пагинации"
parent: ""
properties:
  - urgent_task_ids
  - overdue_task_ids
  - estimated_budget
  - estimated_hours
  - actual_budget
  - actual_hours
  - calculated_at
  - tenant_id
  - viewer_id
relations:
  - summarizes: "[[Task]]"
---
