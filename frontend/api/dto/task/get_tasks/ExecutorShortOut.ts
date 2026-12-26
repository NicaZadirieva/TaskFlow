import type { WorkSchedule } from '@/entities/work-schedule.interface';

export interface ExecutorShortOut {
	work_schedule?: WorkSchedule | null;
	effective_work_schedule?: WorkSchedule;
	id: number;
	task_id?: number;
	user_id: number;

	name: string;
	login: string;
	email: string;

	role_in_task: string;
	is_active: boolean;
	removed: boolean;

	hours?: number | string | null;
	planned?: number | string | null;

	hourly_rate?: number | null;
	remove_reason?: string | null;
	reassigned_reason?: string | null;
}
