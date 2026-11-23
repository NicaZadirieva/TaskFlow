export interface Executor {
	id?: number;
	user_name: string;
	user_id: number;
	task_id?: number;
	tenant_id?: number;
	role_in_task: string;
	assigned_at?: Date;
	is_active: boolean;
	actual_hours: number;
	estimated_hours: number;
	removed?: boolean;
	remove_reason?: string;
	reassigned_reason?: string;
	hourly_rate?: number;
	login: string;
	email: string;
}
