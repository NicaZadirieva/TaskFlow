# User qualifications and schedules

User qualifications are stored in `user_qualification`: one row per working role
and level, with `position` preserving the API list order. User schedules are stored
in `user_work_schedule`: one optional row per user with `strategy`, `start`, `end`
and `daily_hours` columns. Both tables reference the user with cascading deletion.
Tenant authorization continues to use the parent user; API request and response
formats are unchanged. Assignment-specific schedule overrides are unchanged.

Deploy migration `f16bc683dd36` using `alembic upgrade head` from `backend` before
starting the updated application. Stop application writes during this deployment.
The migration copies existing JSON values into typed columns before removing the
two user JSON columns. SQL NULL and JSON null schedules remain absent; missing
schedule fields receive the existing API defaults. Invalid values fail the
transaction instead of silently discarding data. The historical scalar
`qualification_level` is retained because it cannot identify a working role.

The downgrade reconstructs the two JSON columns before dropping the new tables.
