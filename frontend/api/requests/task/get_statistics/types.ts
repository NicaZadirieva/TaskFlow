export interface TaskStatistics {
	overtime?: {
		assignments: number;
		participants: number;
		indicator: string;
		members: {
			user_id: number;
			name: string;
			hours: string;
			cost: string;
			assignments: number;
			task_ids?: number[];
		}[];
	} | null;
	urgent_task_ids: number[];
	overdue_task_ids: number[];
	urgent_tasks: number;
	overdue_tasks: number;
	estimated_budget: string;
	actual_budget: string;
	estimated_hours: string;
	actual_hours: string;
}
