vi.mock('@/api/requests/knowledge/get_events/client/req', () => ({ default: async () => [] }));
vi.mock('@/api/requests/knowledge/get_notifications/client/req', () => ({ default: async () => [] }));
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import TaskEditor from '@/components/ui/task/entities/TaskEditor';
import DeadlineNotifications from '@/components/ui/task/features/DeadlineNotifications';
import getDeadlineWarningsReq from '@/api/requests/task/get_deadline_warnings/client/req';
import updateTaskRequest from '@/api/requests/task/update_task/client/req';
import type { Task } from '@/entities/task.interface';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/api/requests/task/get_deadline_warnings/client/req');
vi.mock('@/api/requests/task/get_overtime_warnings/client/req', () => ({ default: async () => [] }));
vi.mock('@/api/requests/executor/planned_hours/notifications/client/req', () => ({ default: async () => [] }));
vi.mock('@/api/requests/task/update_task/client/req');
vi.mock('@/components/ui/task/features/EditTaskForm', () => ({
	default: ({ saveTask }: { saveTask: (patch: Partial<Task>) => Promise<void> }) => (
		<button onClick={() => void saveTask({ dueDate: new Date('2026-12-01T10:00:00') })}>Исправить срок</button>
	)
}));
vi.mock('@/components/ui/task/features/TaskDetails', () => ({ default: () => null }));
vi.mock('@/components/ui/task/features/TaskActivity', () => ({ default: () => null }));
vi.mock('@/components/ui/task/features/TaskHeader', () => ({ default: () => null }));
vi.mock('@/components/ui/task/features/TaskReferenceMetrics', () => ({ default: () => null }));
vi.mock('@/components/ui/task/features/TaskAssigneeMetrics', () => ({ default: () => null }));
vi.mock('@/components/ui/task/features/FitEstimate', () => ({ default: () => null }));
vi.mock('@/components/ui/assignees/features/DraftAssigneeDialogs', () => ({ default: () => null }));
vi.mock('@/components/ui/assignees/features/TaskAssignees', () => ({ default: () => null }));

it.each(['project_deadline', 'planned_hours'] as const)('removes the %s warning immediately after saving a corrected task deadline', async (kind) => {
	const warning = {
		kind, planned_hours: '10', remaining_hours: '8', available_hours: '2',
		expected_finish: '2026-12-02T18:00:00Z',
		task_id: 1, title: 'Поздняя задача', due_date: '2026-12-02T12:00:00',
		project_id: 7, project_name: 'Проект', project_deadline: '2026-12-01T12:00:00'
	};
	vi.mocked(getDeadlineWarningsReq).mockResolvedValue([warning]);
	vi.mocked(updateTaskRequest).mockImplementation(async () => {
		vi.mocked(getDeadlineWarningsReq).mockResolvedValue([]);
		return 2;
	});
	const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } });
	const task: Task = {
		id: 1, version: 1, title: warning.title, projectId: 7, status: 'OPEN',
		priority: 'medium', dueDate: new Date(warning.due_date), createdAt: new Date(),
		createdBy: 1, overdueDays: 0, hours: {}, budget: {}, assignees: [],
		executorsHours: {}, executorsBudget: {}
	};
	render(
		<QueryClientProvider client={client}>
			<DeadlineNotifications />
			<TaskEditor task={task} canEdit users={[]} />
		</QueryClientProvider>
	);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	expect(await screen.findByRole('link', { name: warning.title })).toBeVisible();
	await userEvent.click(screen.getByRole('button', { name: 'Исправить срок' }));
	expect(await screen.findByText('Нет уведомлений')).toBeVisible();
	expect(screen.queryByRole('link', { name: warning.title })).not.toBeInTheDocument();
	await waitFor(() => expect(updateTaskRequest).toHaveBeenCalledWith(
		expect.objectContaining({ dueDate: new Date('2026-12-01T10:00:00') }), 1
	));
	client.clear();
});
