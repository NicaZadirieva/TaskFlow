---
type: Class
name: GithubLabel
description: "Метка задачи, переиспользуемая внутри tenant"
parent: ""
properties:
  - id
  - tenant_id
  - name
  - created_at
relations:
  - belongs_to: "[[Tenant]]"
  - used_by: "[[Task]]"
---
