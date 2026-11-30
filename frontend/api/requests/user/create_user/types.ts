import { TenantRole, type RoleQualification } from '@/entities/user.interface';
import type { WorkSchedule } from '@/entities/work-schedule.interface';

export interface CreateUserRequest {
	work_schedule?: WorkSchedule;
	login: string;
	password: string;
	name: string;
	email: string;
	tenant_id: number;
	role: TenantRole;
	is_active: boolean;
	hourly_rate?: number;
	qualifications?: RoleQualification[];
}
