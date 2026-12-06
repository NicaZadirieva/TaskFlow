---
type: Class
name: User
description: "Аккаунт пользователя: логин, хеш пароля, имя, контакты, ставка по умолчанию"
parent: ""
properties:
  - id
  - login
  - password_hash
  - name
  - email
  - phone
  - hourly_rate
  - user_type
  - memberships
  - role_assignments
  - qualifications
  - work_schedule
  - active
  - tenant_email
  - login_tenant_selection
  - email_unique_per_tenant
relations:
  - member_of: "[[Tenant]]"
  - has_type: "[[UserType]]"
  - has_many: "[[RoleAssignment]]"
  - has_many: "[[Qualification]]"
  - has_many: "[[Executor]]"
  - has_many: "[[WorkSchedule]]"
  - receives: "[[Notification]]"
---
