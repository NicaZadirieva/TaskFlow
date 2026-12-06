---
type: Class
name: KnowledgeAnswer
description: "Ответ пользователя на вопрос по материалу знаний"
parent: ""
properties:
  - id
  - question_id
  - author_id
  - text
  - created_at
relations:
  - belongs_to: "[[KnowledgeQuestion]]"
  - authored_by: "[[User]]"
  - has_many: "[[ActivityEvent]]"
---
