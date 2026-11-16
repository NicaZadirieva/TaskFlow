import { TenantRole } from '@/api/types/user.types';

/** Returns tasks visible in the frontend lists for the current role. */
export function visibleTasks<T extends { status: string }>(
	tasks: T[],
	role: TenantRole
): T[] {
	if (role === TenantRole.CLIENT) {
		return tasks.filter((task) => task.status !== 'BACKLOG');
	}
	return tasks;
}
