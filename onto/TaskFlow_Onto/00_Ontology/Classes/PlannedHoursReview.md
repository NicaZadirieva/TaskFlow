---
type: Class
name: PlannedHoursReview
description: "Предложение исполнителя изменить плановые часы и решение OWNER"
parent: ""
properties:
  - id
  - assignment_id
  - proposed_hours
  - explanation
  - status
  - owner_id
  - decision
  - created_at
  - decided_at
relations:
  - concerns_assignment: "[[Executor]]"
  - proposed_by: "[[User]]"
  - decided_by: "[[User]]"
  - generates: "[[Notification]]"
  - has_many: "[[ActivityEvent]]"
---
