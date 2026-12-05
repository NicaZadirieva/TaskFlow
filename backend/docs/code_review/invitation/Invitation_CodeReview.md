## 1. Изменения

**Файл**: `app/invitation/service.py`

**Что будет сделано**: `invite()` и `accept()` будут разбиты на оркестратор + приватные функции. Каждая функция будет выполнять одну бизнес-операцию, а её имя будет читаться как название теста. Вложенность в оркестраторах будет ≤ 2.

**Новые функции**:

| Функция | Роль |
| :--- | :--- |
| `hash_token` | Будет вычислять SHA-256 токена (единственный формат) |
| `_generate_invitation_token` | Будет генерировать url-safe токен 32 байта |
| `_ensure_owner` | Будет возвращать 403 для не-OWNER / inactive |
| `_get_task_for_invitation` | Будет брать lock + возвращать 404 |
| `_normalize_email` | Будет приводить email к lowercase |
| `_validate_existing_assignee` | Будет возвращать 409 для CLIENT / inactive / чужого тенанта |
| `_assign_existing_member` | Будет создавать executor для существующего TEAM |
| `_ensure_smtp_configured` | Будет возвращать 503 без SMTP env |
| `_create_or_replace_invitation` | Будет переиспользовать/создавать приглашение + заменять токен + устанавливать срок 7 дней |
| `_send_invitation_and_commit` | Будет выполнять flush → send → commit, rollback + 503 |
| `_find_invitation_by_token` | Будет читать без lock |
| `_lock_invitation_task` | Будет брать lock task и возвращать 410, если task нет |
| `_reload_locked_invitation` | Будет брать lock + возвращать 410, если приглашение использовано |
| `_validate_invitation_expiry` | Будет возвращать 410, если срок истёк |
| `_load_valid_inviter` | Будет возвращать 410, если inviter невалиден |
| `_ensure_email_is_free` | Будет возвращать 409 при гонке email |
| `_validate_new_account` | Будет возвращать 422 для пустого имени / пароля > 72 байт |
| `_build_invited_user` | Будет создавать TEAM + `invited_<hex>` + hash |
| `_assign_invited_user` | Будет создавать executor из invitation |

**Структура оркестраторов**:

- `invite()`: будет выполнять `_ensure_owner` → `_get_task_for_invitation` → развилку `_assign_to_existing_member` / `_invite_by_email`. Ветки будут на уровне 2, каждая будет заканчиваться `return` с `Literal`.
- `accept()`: будет иметь вид `try: await self._accept_flow(dto)` + два `except` (rollback). Логика будет находиться в `_accept_flow` (уровень 2, без вложенности) и `_register_and_assign_invited_user`.

**Закрытые TODO**: будут закрыты TODO «одна вложенность» — оба места (`actor = ...` и `await create_executor(...)`) будут вынесены в `_load_valid_inviter` и `_register_and_assign_invited_user`.