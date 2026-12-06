---
type: Class
name: Permission
description: Возможность выполнить действие над ресурсом
parent: ""
properties:
  - id
  - action
  - resource
  - scope
  - condition
  - effect
  - roles
relations:
  - applies_to: "[[Role]]"
  - protects_resource_type: resource
---
