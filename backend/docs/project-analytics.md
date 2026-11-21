# Project analytics

`GET /v1/task/statistics?project_id=123` filters all counts, task IDs, budgets and hours by project. Tenant and role-based task visibility still apply. The optional parameter must be a positive integer; omitting it preserves the existing API behavior.

The analytics page requires selecting an accessible project and stores its ID in `/?project_id=123`. No statistics are requested before selection.
