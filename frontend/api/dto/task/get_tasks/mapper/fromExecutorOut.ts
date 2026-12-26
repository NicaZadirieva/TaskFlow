import type { ExecutorShortOut } from '@/api/dto/task/get_tasks/ExecutorShortOut';
import type { Executor } from '@/entities/executor.interface';
import { defaultWorkSchedule } from '@/entities/work-schedule.interface';
import toNum from '@/utils/toNum';

export function fromExecutorOut(dto: ExecutorShortOut): Executor {
	return {
		id: dto.id,
		taskId: dto.task_id,
		work_schedule: dto.work_schedule,
		effective_work_schedule: dto.effective_work_schedule ??
			dto.work_schedule ?? { ...defaultWorkSchedule },
		userId: dto.user_id,
		userName: dto.name,
		login: dto.login,
		email: dto.email,
		roleInTask: dto.role_in_task,
		isActive: dto.is_active,
		removed: dto.removed,
		hours: toNum(dto.hours),
		planned: toNum(dto.planned),
		hourlyRate: dto.hourly_rate ? dto.hourly_rate : 0,
		removeReason: dto.remove_reason ? dto.remove_reason : undefined,
		reassignedReason: dto.reassigned_reason ? dto.reassigned_reason : undefined
	};
}
