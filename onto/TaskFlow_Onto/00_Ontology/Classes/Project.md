---
type: Class
name: Project
description: "Проект в рамках тенанта: задачи, бюджет часов, дедлайн, заказчик, вычисляемые прогресс и стоимость"
parent: ""
properties:
  - id
  - tenant_id
  - name
  - description
  - budget_hours
  - deadline
  - client_id
  - tasks
  - progress_percent
  - estimated_cost
  - project_started
relations:
  - belongs_to: "[[Tenant]]"
  - has_many: "[[Task]]"
  - has_client: "[[User]]"
  - has_rates: "[[Rate]]"
---