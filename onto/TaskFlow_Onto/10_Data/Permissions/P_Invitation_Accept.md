---
type: Permission
id: P_Invitation_Accept
action: accept
resource: "[[Invitation]]"
scope: public_token
condition: token_valid = true AND token_not_expired = true AND token_not_used = true AND name_provided = true AND password_provided = true
effect: allow
roles:
    - "[[Public]]"
related_permissions:
  - "[[P_Invitation_Create]]"
description: "Принять приглашение по email без авторизации: token, name, password; возвращает 204; ссылка действует 7 дней и используется один раз"
---
