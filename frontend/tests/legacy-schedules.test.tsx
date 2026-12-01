import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import TaskAssignee from '@/components/ui/assignees/features/TaskAssignee';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import { fromExecutorOut } from '@/api/dto/task/get_tasks/mapper/fromExecutorOut';
import changeWorkSchedule from '@/api/requests/executor/change_work_schedule/client/req';

vi.mock('@/api/requests/executor/change_work_schedule/client/req');

const legacyExecutor = {
	id: 8,
	user_id: 4,
	name: 'Анна',
	login: 'anna',
	email: 'anna@example.com',
	role_in_task: 'QA',
	is_active: true,
	removed: false,
	hours: 12,
	planned: 10
};

it('lets the owner configure an old assignment without nested task ID or schedule', async () => {
	vi.mocked(changeWorkSchedule).mockResolvedValue();
	const assignee = fromTaskOut({
		id: 3,
		tenant_id: 1,
		title: 'Старая задача',
		status: 'OPEN',
		priority: 'medium',
		created_at: '2026-01-01T00:00:00',
		created_by: 1,
		overdue_days: 0,
		tags: [],
		executors: [legacyExecutor]
	}).assignees[0];
	expect(assignee.taskId).toBe(3);
	expect(assignee.hours).toBe(12);
	const client = new QueryClient();
	const user = userEvent.setup();
	render(
		<QueryClientProvider client={client}>
			<TaskAssignee assignee={assignee} onChoose={vi.fn()} onUndo={vi.fn()} />
		</QueryClientProvider>
	);
	expect(screen.getByText('Местный интервал: 09:00–18:00')).toBeVisible();
	await user.click(screen.getByRole('button', { name: 'Рабочие часы' }));
	await user.click(
		screen.getByRole('switch', { name: 'Использовать настройки профиля' })
	);
	await user.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() =>
		expect(changeWorkSchedule).toHaveBeenCalledWith({
			task_id: 3,
			user_id: 4,
            assignment_id: 8,
			work_schedule: {
				strategy: 'interval',
				start: '09:00',
				end: '18:00',
				daily_hours: 8
			}
		})
	);
	client.clear();
});

it('preserves an existing override when the effective schedule is missing', () => {
	const schedule = {
		strategy: 'daily_norm' as const,
		start: '10:00',
		end: '16:00',
		daily_hours: 6
	};
	expect(
		fromExecutorOut({ ...legacyExecutor, work_schedule: schedule })
			.effective_work_schedule
	).toEqual(schedule);
});

it('does not expose owner schedule controls for old assignments to a team member', () => {
	const client = new QueryClient();
	render(
		<QueryClientProvider client={client}>
			<TaskAssignee
				assignee={{ ...fromExecutorOut(legacyExecutor), taskId: 3 }}
				canEdit={false}
				onChoose={vi.fn()}
				onUndo={vi.fn()}
			/>
		</QueryClientProvider>
	);
	expect(
		screen.queryByRole('button', { name: 'Рабочие часы' })
	).not.toBeInTheDocument();
	client.clear();
});
