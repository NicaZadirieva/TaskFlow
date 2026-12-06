---
type: Permission
id: P_Planned_Hours_Challenge
action: challenge
resource: "[[PlannedHoursReview]]"
scope: assignment
condition: "role = TEAM AND assignment.user_id = current_user.id AND assignment.is_active = true AND review.status = pending"
effect: allow
roles:
  - "[[TEAM]]"
description: "Оспорить плановые часы своего назначения, предложив оценку с пояснением"
---
