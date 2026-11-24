import { Executor } from '@/entities/executor.interface';
import CreateTaskExecutor from '../CreateTaskExecutor';

/** Converts an assignee into the backend task creation payload. */
export default function toCreateTaskExecutor(
	executor: Executor
): CreateTaskExecutor {
	return {
		user_id: executor.userId,
		login: executor.login,
		role_in_task: executor.roleInTask,
		is_active: executor.isActive,
		hours: executor.hours ?? 0,
		planned: executor.planned ?? 0,
		hourly_rate: executor.hourlyRate ?? 0
	};
}
