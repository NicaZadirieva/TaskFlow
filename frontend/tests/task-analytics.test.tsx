import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import TaskAnalytics from '@/components/ui/task/widgets/TaskAnalytics/TaskAnalytics';
import getTaskStatisticsReq from '@/api/requests/task/get_statistics/client/req';
import { parseFilters } from '@/lib/taskFiltersUrl';

vi.mock('@/api/requests/task/get_statistics/client/req');

it('retries a failed request and shows empty statistics as zeros', async () => {
	vi.mocked(getTaskStatisticsReq)
		.mockRejectedValueOnce(new Error('Unavailable'))
		.mockResolvedValue({
			urgent_tasks: 0,
			overdue_tasks: 0,
			estimated_budget: '0',
			actual_budget: '0',
			estimated_hours: '0',
			actual_hours: '0'
		});
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } }
	});
	const user = userEvent.setup();
	render(
		<QueryClientProvider client={client}>
			<TaskAnalytics />
		</QueryClientProvider>
	);
	expect(
		await screen.findByText('Не удалось загрузить статистику')
	).toBeVisible();
	await user.click(screen.getByRole('button', { name: 'Повторить' }));
	expect(
		await screen.findByRole('region', { name: 'Аналитика задач' })
	).toBeVisible();
	expect(screen.getByText('Срочные задачи')).toBeVisible();
	expect(screen.getByText('Просроченные задачи')).toBeVisible();
	expect(screen.getByText('Бюджет и время')).toBeVisible();
	expect(screen.getAllByText('0')).toHaveLength(6);
	client.clear();
});

it('links to matching task filters and groups budget and hours with spaces', async () => {
	vi.mocked(getTaskStatisticsReq).mockResolvedValue({
		urgent_tasks: 3,
		overdue_tasks: 2,
		estimated_budget: '1234567.89',
		actual_budget: '2345678.12',
		estimated_hours: '3456.78',
		actual_hours: '4567.89'
	});
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } }
	});
	render(
		<QueryClientProvider client={client}>
			<TaskAnalytics />
		</QueryClientProvider>
	);
	const urgentLink = await screen.findByRole('link', {
		name: 'Срочные задачи'
	});
	const overdueLink = screen.getByRole('link', { name: 'Просроченные задачи' });
	const urgentUrl = new URL(
		urgentLink.getAttribute('href')!,
		'http://localhost'
	);
	const overdueUrl = new URL(
		overdueLink.getAttribute('href')!,
		'http://localhost'
	);
	expect(urgentUrl.pathname).toBe('/tasks');
	expect(parseFilters(urgentUrl.searchParams)).toMatchObject({
		priority: ['high', 'critical'],
		status: ['OPEN', 'IN_PROGRESS', 'BACKLOG']
	});
	expect(overdueUrl.pathname).toBe('/tasks');
	expect(parseFilters(overdueUrl.searchParams).deadline).toEqual(['overdue']);
	for (const value of ['1 234 567', '2 345 678', '3 456', '4 567']) {
		expect(screen.getByText(value)).toBeVisible();
	}
	client.clear();
});
