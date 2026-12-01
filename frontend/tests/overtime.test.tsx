import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import UpdateTimeCostModal from '@/components/ui/assignees/features/UpdateTimeCostModal';
import OvertimeAnalytics from '@/components/ui/task/entities/OvertimeAnalytics';
import addHours from '@/api/requests/executor/add_hours/client/req';
import AssignmentWorkSchedule from '@/components/ui/assignees/features/AssignmentWorkSchedule';
import changeWorkSchedule from '@/api/requests/executor/change_work_schedule/client/req';

vi.mock('@/api/requests/executor/add_hours/client/req');
vi.mock('@/api/requests/executor/change_work_schedule/client/req');

it('restores the specialist profile schedule from a task override', async () => {
	vi.mocked(changeWorkSchedule).mockResolvedValue();
	const client = new QueryClient();
	const user = userEvent.setup();
	render(
		<QueryClientProvider client={client}>
			<AssignmentWorkSchedule
				taskId={3}
				assignee={{
					id: 8,
					userId: 4,
					userName: 'Анна',
					roleInTask: 'QA',
					isActive: true,
					login: 'anna',
					email: 'anna@example.com',
					work_schedule: {
						strategy: 'daily_norm',
						start: '09:00',
						end: '18:00',
						daily_hours: 6
					}
				}}
			/>
		</QueryClientProvider>
	);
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
			work_schedule: null
		})
	);
	client.clear();
});

it('requires specialist local start and sends its value without timezone conversion', async () => {
	vi.mocked(addHours).mockResolvedValue();
	const client = new QueryClient();
	const user = userEvent.setup();
	const close = vi.fn();
	render(
		<QueryClientProvider client={client}>
			<UpdateTimeCostModal
				open
				taskId={3}
				assignee={{
					id: 8,
					userId: 4,
					userName: 'Анна',
					roleInTask: 'QA',
					isActive: true,
					login: 'anna',
					email: 'anna@example.com'
				}}
				onClose={close}
			/>
		</QueryClientProvider>
	);
	const fields = screen.getAllByRole('spinbutton');
	fireEvent.change(fields[0], { target: { value: '2' } });
	await user.click(screen.getByRole('button', { name: 'Сохранить' }));
	expect(await screen.findByText('Укажите местное время начала')).toBeVisible();
	expect(addHours).not.toHaveBeenCalled();
	fireEvent.change(screen.getByLabelText('Дата и время начала у специалиста'), {
		target: { value: '2026-11-30T23:00' }
	});
	await user.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() =>
		expect(addHours).toHaveBeenCalledWith(
			expect.objectContaining({
				id: 8,
				task_id: 3,
				user_id: 4,
				today_hours_to_add: 2,
				local_started_at: '2026-11-30T23:00'
			})
		)
	);
	expect(close).toHaveBeenCalledOnce();
	client.clear();
});

it('shows each member cost and the unbounded assignments-per-member indicator', () => {
	render(
		<OvertimeAnalytics
			data={{
				assignments: 6,
				participants: 3,
				indicator: '2.00',
				members: [
					{
						user_id: 1,
						name: 'Анна',
						hours: '4.00',
						cost: '6000.00',
						assignments: 3,
						task_ids: [11, 22, 33]
					},
					{
						user_id: 2,
						name: 'Борис',
						hours: '1.00',
						cost: '1500.50',
						assignments: 0,
						task_ids: []
					}
				]
			}}
		/>
	);
	expect(
		screen.getByText('6 назначений с переработкой / 3 текущих исполнителей.')
	).toBeVisible();
	expect(screen.getByText('Анна')).toBeVisible();
	expect(screen.getByRole('link', { name: 'Анна' })).toHaveAttribute(
		'href',
		'/tasks?view=list&ids=11,22,33&reportProject=allProjects&reportType=overtimeTasks'
	);
	expect(screen.getByText('6000.00')).toBeVisible();
	expect(screen.getByText('Общая стоимость переработок')).toBeVisible();
	expect(screen.getByRole('link', { name: 'Борис' })).toHaveAttribute(
		'href',
		'/tasks?view=list&ids=0&reportProject=allProjects&reportType=overtimeTasks'
	);
	expect(screen.getByText('7 500')).toBeVisible();
	const table = screen.getByRole('table');
	const total = screen.getByText('Общая стоимость переработок');
	expect(
		table.compareDocumentPosition(total) & Node.DOCUMENT_POSITION_FOLLOWING
	).toBeTruthy();
});
