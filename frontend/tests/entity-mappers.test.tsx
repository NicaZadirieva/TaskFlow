import { expect, it, vi } from 'vitest';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import { toCreateTaskRequest } from '@/api/dto/task/create/mapper/toCreateTaskRequest';
import { fromUserDto } from '@/api/dto/user/get_users/mappers/fromUserDto';
import { TenantRole } from '@/entities/user.interface';
import changeUserReq from '@/api/requests/user/change_user/client/req';
import isMockEnabled from '@/utils/isMockEnabled';

vi.mock('@/utils/isMockEnabled');

it('maps task and executor fields to camelCase and serializes snake_case payloads', () => {
	const task = fromTaskOut({
		id: 1,
		tenant_id: 2,
		project_id: 3,
		title: 'Task',
		status: 'OPEN',
		priority: 'medium',
		created_by: 4,
		created_at: '2026-11-24T10:00:00Z',
		due_date: '2026-11-25T10:00:00Z',
		estimation_failed: true,
		task_images: ['image.png'],
		tags: [],
		overdue_days: 0,
		executors: [
			{
				id: 5,
				user_id: 6,
				name: 'User',
				login: 'user',
				email: 'user@example.test',
				role_in_task: 'Developer',
				is_active: true,
				removed: false,
				hourly_rate: 100,
				hours: 2,
				planned: 3,
				remove_reason: 'Reason'
			}
		]
	});
	expect(task).toMatchObject({
		projectId: 3,
		createdBy: 4,
		estimationFailed: true,
		taskImages: ['image.png'],
		dueDate: new Date('2026-11-25T10:00:00Z')
	});
	expect(task.assignees[0]).toMatchObject({
		userId: 6,
		userName: 'User',
		roleInTask: 'Developer',
		isActive: true,
		hourlyRate: 100,
		removeReason: 'Reason'
	});
	expect(task).not.toHaveProperty('due_date');
	expect(task.assignees[0]).not.toHaveProperty('user_id');
	const payload = toCreateTaskRequest(task);
	expect(payload).toMatchObject({
		project_id: 3,
		due_date: '2026-11-25T10:00:00.000Z',
		task_images: ['image.png'],
		executors: [
			expect.objectContaining({
				user_id: 6,
				role_in_task: 'Developer',
				hourly_rate: 100,
				is_active: true
			})
		]
	});
	expect(payload).not.toHaveProperty('projectId');
});

it('maps user entities and preserves the backend contract when saving', async () => {
	const user = fromUserDto({
		id: 1,
		tenant_id: 2,
		name: 'User',
		login: 'user',
		email: 'user@example.test',
		role: TenantRole.TEAM,
		is_active: false,
		hourly_rate: 100
	});
	expect(user).toMatchObject({ isActive: false, hourlyRate: 100 });
	expect(user).not.toHaveProperty('is_active');
	vi.mocked(isMockEnabled).mockReturnValue(false);
	const request = vi
		.spyOn(globalThis, 'fetch')
		.mockResolvedValue(new Response(null, { status: 204 }));
	try {
		await changeUserReq(user.id, user);
		const body = JSON.parse(request.mock.calls[0][1]?.body as string);
		expect(body).toMatchObject({ is_active: false, hourly_rate: 100 });
		expect(body).not.toHaveProperty('isActive');
		expect(body).not.toHaveProperty('hourlyRate');
	} finally {
		request.mockRestore();
	}
});
