# Project clients

Projects support multiple clients. Owners assign each client `primary` or
`secondary` importance. Both groups have identical project and task access;
BACKLOG tasks remain hidden from clients. Client assignments must refer to active
CLIENT users in the owner's tenant. Only owners can change assignments.

`POST /v1/project/create` accepts `clients`, an array of objects with `user_id`,
`importance`, and optional `job_title` (150 characters), `contact_topics` (2000),
`phone` (100), and `contact_time` (250). Contact time is free text so callers can
include weekdays and time zones. Duplicate clients are rejected. The legacy
`client_id` creation parameter remains supported, but cannot be combined with
nonempty `clients`.

`PUT /v1/project/{id}/clients` replaces the complete list using `{ "clients": [] }`.
An empty list removes all client access. Project detail and list responses include
client names, importance, and contact details. In the UI, importance labels appear
only for OWNER and TEAM; CLIENT sees the contact list without those labels.

Apply Alembic migration `d13ca240a001` before starting the updated application.
It preserves existing project clients as primary clients. Downgrading retains one
primary client in the legacy column; extra clients and contact details cannot be
represented by the old schema and are lost on downgrade.
