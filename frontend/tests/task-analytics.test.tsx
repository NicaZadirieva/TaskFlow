import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import TaskAnalytics from '@/components/ui/task/widgets/TaskAnalytics';
import getTaskStatisticsReq from '@/api/requests/task/get_statistics/client/req';
import { filtersToSearchParams, parseFilters } from '@/lib/taskFiltersUrl';

vi.mock('@/api/requests/task/get_statistics/client/req');

it('retries a failed request and shows empty statistics as zeros', async () => {
	vi.mocked(getTaskStatisticsReq)
		.mockRejectedValueOnce(new Error('Unavailable'))
		.mockResolvedValue({
			urgent_task_ids: [],
			overdue_task_ids: [],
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
			<TaskAnalytics projectId={7} projectName="Проект" />
		</QueryClientProvider>
	);
	expect(
		await screen.findByText('Не удалось загрузить статистику')
	).toBeVisible();
	await user.click(screen.getByRole('button', { name: 'Повторить' }));
	expect(
		await screen.findByRole('region', { name: 'Аналитика задач' })
	).toBeVisible();
	expect(getTaskStatisticsReq).toHaveBeenLastCalledWith(7);
	expect(screen.getByText('Срочные задачи')).toBeVisible();
	expect(screen.getByText('Просроченные задачи')).toBeVisible();
	expect(screen.getByText('Бюджет и время')).toBeVisible();
	expect(screen.getAllByText('0')).toHaveLength(6);
	expect(screen.getAllByRole('link')[0]).toHaveAttribute(
		'href',
		'/tasks?view=list&ids=0&reportProject=%D0%9F%D1%80%D0%BE%D0%B5%D0%BA%D1%82&reportType=urgentTasks'
	);
	client.clear();
});

it('links to exact task IDs and groups budget and hours with spaces', async () => {
	vi.mocked(getTaskStatisticsReq).mockResolvedValue({
		urgent_task_ids: [11, 22, 33],
		overdue_task_ids: [22, 44],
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
			<TaskAnalytics
				projectId={7}
				projectName="Проект"
				projectBudget="1000000"
			/>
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
	expect(urgentUrl.searchParams.get('reportProject')).toBe('Проект');
	expect(urgentUrl.searchParams.get('reportType')).toBe('urgentTasks');
	expect(overdueUrl.searchParams.get('reportType')).toBe('overdueTasks');
	expect(urgentUrl.pathname).toBe('/tasks');
	expect(urgentUrl.searchParams.get('ids')).toBe('11,22,33');
	expect(overdueUrl.pathname).toBe('/tasks');
	expect(overdueUrl.searchParams.get('ids')).toBe('22,44');
	expect(urgentUrl.searchParams.get('view')).toBe('list');
	expect(urgentUrl.searchParams.has('priority')).toBe(false);
	expect(overdueUrl.searchParams.has('deadline')).toBe(false);
	for (const value of ['1 234 567', '2 345 678', '3 456', '4 567']) {
		expect(screen.getByText(value)).toBeVisible();
	}
	expect(
		screen.getByText('План задач превышает бюджет проекта на 234 567,89 ₽.')
	).toBeVisible();
	client.clear();
});

it('preserves explicit IDs while ignoring task filters, including empty selections', () => {
	const filters = parseFilters(
		new URLSearchParams(
			'ids=11,22&priority=low&status=DONE&q=hidden&offset=100'
		)
	);
	const search = filtersToSearchParams(filters);
	expect(search.get('ids')).toBe('11,22');
	expect(search.get('offset')).toBe('100');
	expect(search.has('priority')).toBe(false);
	expect(search.has('status')).toBe(false);
	expect(search.has('q')).toBe(false);
	expect(
		filtersToSearchParams(parseFilters(new URLSearchParams('ids=0'))).get('ids')
	).toBe('0');
});
