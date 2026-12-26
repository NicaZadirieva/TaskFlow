export interface TaskStatistics {
	overtime_rule?: {
		specialists: {
			user_id: number;
			threshold_hours: string;
			first_hours_coefficient: string;
			subsequent_hours_coefficient: string;
			application_order: 'daily' | 'cumulative';
		}[];
	} | null;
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
