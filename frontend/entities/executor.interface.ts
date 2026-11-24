export interface Executor {
	id?: number;
	user_id: number;
	user_name: string;
	task_id?: number;
	tenant_id?: number;
	role_in_task: string;
	assigned_at?: Date;
	is_active: boolean;
	login: string;
	email: string;
	hours?: number;
	planned?: number;
	removed?: boolean;
	remove_reason?: string;
	reassigned_reason?: string;
	hourly_rate?: number;
}
