vi.mock('@/api/requests/knowledge/get_events/client/req', () => ({ default: async () => [] }));
vi.mock('@/api/requests/knowledge/get_notifications/client/req', () => ({ default: async () => [] }));
vi.mock('@/api/requests/notifications/get_notifications/client/req', () => ({ default: vi.fn(async () => []) }));
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import DeadlineNotifications from '@/components/ui/task/features/DeadlineNotifications';
import getDeadlineWarningsReq from '@/api/requests/task/get_deadline_warnings/client/req';
import getNotifications from '@/api/requests/notifications/get_notifications/client/req';
vi.mock('@/api/requests/executor/planned_hours/notifications/client/req', () => ({ default: async () => [] }));

vi.mock('@/api/requests/task/get_deadline_warnings/client/req');
vi.mock('@/api/requests/task/get_overtime_warnings/client/req', () => ({ default: async () => [] }));

it('shows only the newest created notification when alert types differ', async () => {
	vi.mocked(getNotifications).mockResolvedValue([
		{
			id: 1, project_id: 7, notification_type: 'task_deadline', title: 'Старое уведомление',
			payload: { task_id: 4, alert_type: 'project_deadline' }, status: 'open', view_at: null,
			sent_at: '2026-12-01T10:00:00Z', created_at: '2026-12-01T10:00:00Z', resolved_at: null
		},
		{
			id: 2, project_id: 7, notification_type: 'task_deadline', title: 'Последнее уведомление',
			payload: { task_id: 4, alert_type: 'planned_hours' }, status: 'resolved', view_at: null,
			sent_at: '2026-12-02T10:00:00Z', created_at: '2026-12-02T10:00:00Z', resolved_at: '2026-12-02T10:00:00Z'
		}
	]);
	const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
	render(<QueryClientProvider client={client}><DeadlineNotifications /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	expect(await screen.findByText('Последнее уведомление')).toBeVisible();
	expect(screen.queryByText('Старое уведомление')).not.toBeInTheDocument();
	expect(screen.getByRole('button', { name: 'Отметить прочитанным' })).toBeVisible();
	client.clear();
});

it('shows remaining effort and the expected finish alongside the project warning', async () => {
	const warning = {
		task_id: 1, title: 'Задача', due_date: '2026-12-01T12:00:00',
		project_id: 7, project_name: 'Проект', project_deadline: '2026-11-30T12:00:00'
	};
	vi.mocked(getDeadlineWarningsReq).mockResolvedValue([
		warning,
		{ ...warning, kind: 'planned_hours', planned_hours: '10', remaining_hours: '8', available_hours: '2', expected_finish: '2026-12-01T18:00:00Z' }
	]);
	const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
	render(<QueryClientProvider client={client}><DeadlineNotifications /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	expect(await screen.findByText('Плановые часы не помещаются до дедлайна')).toBeVisible();
	expect(screen.getByText('Задача выходит за срок проекта')).toBeVisible();
	expect(screen.getByText('Осталось работы: 8.00 ч')).toBeVisible();
	expect(screen.getByText('До дедлайна: 2.00 ч')).toBeVisible();
	expect(screen.getByText((text) => text.startsWith('Расчётное завершение:'))).toBeVisible();
	expect(screen.getAllByRole('link', { name: 'Задача' })).toHaveLength(2);
	client.clear();
});

it('lists every conflicting task with its link and both deadlines', async () => {
	vi.mocked(getDeadlineWarningsReq).mockResolvedValue([1, 2].map((id) => ({
		task_id: id,
		title: `Задача ${id}`,
		due_date: '2026-12-02T12:00:00',
		project_id: 7,
		project_name: 'Проект',
		project_deadline: '2026-12-01T12:00:00'
	})));
	const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
	render(<QueryClientProvider client={client}><DeadlineNotifications /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	for (const id of [1, 2]) {
		expect(await screen.findByRole('link', { name: `Задача ${id}` })).toHaveAttribute('href', `/task/${id}`);
	}
	expect(screen.getAllByText('Задача выходит за срок проекта')).toHaveLength(2);
	expect(screen.getAllByText((text) => text.startsWith('Срок задачи:'))).toHaveLength(2);
	expect(screen.getAllByText((text) => text.startsWith('Проект «Проект»:'))).toHaveLength(2);
	client.clear();
});

it('formats deadline times in the tenant timezone', async () => {
	vi.mocked(getDeadlineWarningsReq).mockResolvedValue([{
		task_id: 3,
		title: 'Задача с часовым поясом',
		due_date: '2026-12-02T12:00:00Z',
		timezone: 'Asia/Yekaterinburg'
	}]);
	const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
	render(<QueryClientProvider client={client}><DeadlineNotifications /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	expect(await screen.findByText('Срок задачи: 02.12.2026, 17:00')).toBeVisible();
	client.clear();
});
