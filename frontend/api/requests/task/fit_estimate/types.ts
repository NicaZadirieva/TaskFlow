export interface FitEstimateRequest {
	qualification?: { minimum_level?: number | null; preferred_level?: number };
	role_requirements?: { role: string; count: number }[];
	project_id?: number | null;
	task_id?: number;
	version?: number;
	estimated_hours: string;
	estimated_budget: string;
	draft_executors: { user_id: number; role_in_task: string; planned: string }[];
}

export interface FitEstimateResponse {
	additions: {
		qualification?: {
			level?: number;
			score: string;
			risk: 'low' | 'high' | 'unknown';
		};
		user_id: number;
		login: string;
		name: string;
		email: string;
		role_in_task: string;
		hours: string;
		planned: string;
		hourly_rate: number;
		is_active: boolean;
	}[];
	planned_hours: string;
	planned_budget: string;
	hours_delta: string;
	budget_delta: string;
	exact: boolean;
}
