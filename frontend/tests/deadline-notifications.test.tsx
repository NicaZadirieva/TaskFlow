import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import DeadlineNotifications from '@/components/ui/task/features/DeadlineNotifications';
import getDeadlineWarningsReq from '@/api/requests/task/get_deadline_warnings/client/req';

vi.mock('@/api/requests/task/get_deadline_warnings/client/req');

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
