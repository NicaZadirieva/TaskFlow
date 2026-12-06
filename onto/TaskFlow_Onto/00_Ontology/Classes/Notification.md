---
type: Class
name: Notification
description: "Уведомление пользователю, например о возможности оспорить плановые часы"
parent: ""
properties:
  - id
  - recipient_id
  - event_type
  - resource_type
  - resource_id
  - created_at
  - is_read
relations:
  - delivered_to: "[[User]]"
  - concerns: "[[PlannedHoursReview]]"
---
