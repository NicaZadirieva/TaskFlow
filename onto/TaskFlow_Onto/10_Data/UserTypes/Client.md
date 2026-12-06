---
type: UserType
name: CLIENT
description: "Заказчик. Привязывается к конкретному проекту. Видит только свои проекты."
default_role: "[[CLIENT]]"
is_assignable: false
can_be_invited: false
tenant_scoped: true
restrictions:
  - "не видит BACKLOG"
  - "не может создавать задачи"
  - "не может управлять материалами базы знаний"
  - "не получает список исполнителей в ответах API задачи"
  - "не видит блок «Запланированные значения» на странице задачи"
  - "не может менять статус задачи"
  - "не может назначать людей"
related_roles:
  - "[[CLIENT]]"
related_user_type_of:
  - "[[User]]"
---
