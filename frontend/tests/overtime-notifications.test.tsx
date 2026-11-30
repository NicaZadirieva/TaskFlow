vi.mock('@/api/requests/knowledge/get_events/client/req', () => ({ default: async () => [] }));
vi.mock('@/api/requests/knowledge/get_notifications/client/req', () => ({ default: async () => [] }));
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import DeadlineNotifications from '@/components/ui/task/features/DeadlineNotifications';
import getOvertimeWarnings from '@/api/requests/task/get_overtime_warnings/client/req';
import eventText from '@/components/ui/task/features/TaskActivityEvents/eventText';

vi.mock('@/api/requests/task/get_overtime_warnings/client/req');
vi.mock('@/api/requests/task/get_deadline_warnings/client/req', () => ({
	default: async () => []
}));
vi.mock(
	'@/api/requests/executor/planned_hours/notifications/client/req',
	() => ({ default: async () => [] })
);

it('shows one project total with links to overtime tasks', async () => {
	vi.mocked(getOvertimeWarnings).mockResolvedValue([
		{
			project_id: 7,
			project_name: 'Проект',
			hours: '3.50',
			cost: '5250.00',
			task_ids: [11, 22]
		}
	]);
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } }
	});
	render(
		<QueryClientProvider client={client}>
			<DeadlineNotifications />
		</QueryClientProvider>
	);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	expect(await screen.findByText('Переработки по проекту')).toBeVisible();
	expect(screen.getByText('Переработка: 3.50 ч')).toBeVisible();
	expect(screen.getByText('Стоимость переработок: 5250.00 ₽')).toBeVisible();
	expect(screen.getByRole('link', { name: 'Проект «Проект»' })).toHaveAttribute(
		'href',
		'/tasks?view=list&ids=11,22'
	);
	client.clear();
});

it('shows no project alert when overtime is zero', async () => {
	vi.mocked(getOvertimeWarnings).mockResolvedValue([]);
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } }
	});
	render(
		<QueryClientProvider client={client}>
			<DeadlineNotifications />
		</QueryClientProvider>
	);
	await userEvent.click(screen.getByRole('button', { name: 'Уведомления' }));
	expect(await screen.findByText('Нет уведомлений')).toBeVisible();
	expect(screen.queryByText('Переработки по проекту')).not.toBeInTheDocument();
	client.clear();
});

it('displays overtime as the failed-estimate reason', () => {
	expect(
		eventText({
			id: 1,
			actor_id: 1,
			actor_name: 'Анна',
			kind: 'estimation_failed',
			details: { reason: 'Переработка' },
			created_at: '2026-11-30T10:00:00Z'
		})
	).toBe('Отмечена неудачная оценка — Переработка');
});
