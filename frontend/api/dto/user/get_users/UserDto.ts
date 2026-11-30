import type { RoleQualification } from '@/entities/user.interface';
import type { WorkSchedule } from '@/entities/work-schedule.interface';
import { TenantRole } from '@/api/types/user.types';

export default interface UserDto {
	work_schedule?: WorkSchedule;
	id: number;
	login: string;
	tenant_id: number;
	role: TenantRole;
	name: string;
	email: string;
	is_active: boolean;
	hourly_rate?: number;
	qualifications?: RoleQualification[];
}
