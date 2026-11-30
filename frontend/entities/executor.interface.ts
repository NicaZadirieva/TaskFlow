import type { WorkSchedule } from './work-schedule.interface';

export interface Executor {
	work_schedule?: WorkSchedule | null;
	effective_work_schedule?: WorkSchedule;
	id?: number;
	userId: number;
	userName: string;
	taskId?: number;
	tenantId?: number;
	roleInTask: string;
	assignedAt?: Date;
	isActive: boolean;
	login: string;
	email: string;
	hours?: number;
	planned?: number;
	removed?: boolean;
	removeReason?: string;
	reassignedReason?: string;
	hourlyRate?: number;
}
