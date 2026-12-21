export interface TaskDeadlineWarning {
	kind?: 'project_deadline' | 'planned_hours';
	task_id: number;
	title: string;
	due_date: string;
	project_id?: number | null;
	project_name?: string | null;
	project_deadline?: string | null;
	planned_hours?: number | string | null;
	remaining_hours?: number | string | null;
	available_hours?: number | string | null;
	expected_finish?: string | null;
	timezone?: string;
}
