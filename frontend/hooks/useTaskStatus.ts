import { useMutation, useQueryClient } from '@tanstack/react-query';
import { message } from 'antd';
import updateTaskStatus from '@/api/requests/task/update_status/client/req';
import type GetCurrentUserResponse from '@/api/dto/user/get_current_user/GetCurrentUserResponse';
import { TenantRole } from '@/api/types/user.types';
import type { Status, Task } from '@/entities/task.interface';

/** Save card status changes and refresh task lists; report failed or stale writes. */
export function useTaskStatus(task: Task, currentUser: GetCurrentUserResponse) {
	const queryClient = useQueryClient();
	const canChangeStatus = currentUser.role === TenantRole.OWNER || (
		currentUser.role === TenantRole.TEAM && task.assignees.some(
			(assignee) => assignee.userId === currentUser.user_id &&
				assignee.isActive && !assignee.removed
		)
	);
	const mutation = useMutation({
		mutationFn: (status: Status) => {
			if (!canChangeStatus || task.version == null) {
				throw new Error('Смена статуса недоступна — обновите задачу');
			}
			return updateTaskStatus(task.id, task.version, status);
		},
		onSuccess: (version, status) => {
			void queryClient.invalidateQueries({ queryKey: ['deadline-warnings'] });
			queryClient.setQueriesData<Task[]>({ queryKey: ['tasks'] }, (tasks) =>
				tasks?.map((current) => current.id === task.id &&
					(current.version ?? 0) <= version
					? { ...current, status, version }
					: current
				)
			);
			message.success('Статус задачи изменён');
		},
		onError: (error) => {
			message.error(error.message || 'Не удалось изменить статус');
		},
		onSettled: () => queryClient.invalidateQueries({ queryKey: ['tasks'] })
	});
	return {
		onChange: canChangeStatus ? mutation.mutate : undefined,
		disabled: mutation.isPending || task.version == null,
		loading: mutation.isPending
	};
}
