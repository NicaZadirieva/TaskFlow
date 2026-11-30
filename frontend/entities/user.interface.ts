import type { WorkSchedule } from './work-schedule.interface';

export enum TenantRole {
	OWNER = 'OWNER',
	CLIENT = 'CLIENT',
	TEAM = 'TEAM'
}

export interface RoleQualification {
	role: string;
	level: number;
}

export interface User {
	work_schedule?: WorkSchedule;
	id: number;
	name: string;
	email: string;
	role: TenantRole;
	isActive: boolean;
	hourlyRate?: number;
	qualifications?: RoleQualification[];
	login: string;
}
