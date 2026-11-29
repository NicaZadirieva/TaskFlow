import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import HoursNotification from '@/components/ui/task/features/HoursNotification';
import disputeHoursReq from '@/api/requests/executor/planned_hours/dispute/client/req';
import decideHoursReq from '@/api/requests/executor/planned_hours/decision/client/req';
import type { HoursNotification as Notification } from '@/api/requests/executor/planned_hours/types';

vi.mock('@/api/requests/executor/planned_hours/dispute/client/req');
vi.mock('@/api/requests/executor/planned_hours/decision/client/req');

const item: Notification = {
	assignment_id: 10, task_id: 1, title: 'Отчёты', description: 'Сформировать отчёт по проекту',
	user_name: 'Исполнитель', role_in_task: 'Backend', planned: '5', proposed: null,
	reason: null, status: 'assigned', review_id: null, version: 3, can_dispute: true,
	can_decide: false, project_name: 'Проект', project_hours: null, proposed_project_hours: null,
	project_budget: null, proposed_project_budget: null
};

it('opens work details and submits the assignee estimate with a reason', async () => {
	vi.mocked(disputeHoursReq).mockResolvedValue(undefined);
	const client = new QueryClient();
	render(<QueryClientProvider client={client}><HoursNotification item={item} /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Оспорить часы' }));
	await waitFor(() => expect(screen.getByText(item.description!)).toBeVisible());
	await userEvent.clear(screen.getByRole('spinbutton'));
	await userEvent.type(screen.getByRole('spinbutton'), '8.5');
	await userEvent.type(screen.getByRole('textbox'), 'Нужна дополнительная интеграция');
	await userEvent.click(screen.getByRole('button', { name: 'Отправить OWNER' }));
	await vi.waitFor(() => expect(disputeHoursReq).toHaveBeenCalledWith(10, {
		task_id: 1, version: 3, hours: 8.5, reason: 'Нужна дополнительная интеграция'
	}));
	client.clear();
});

it('shows project impact before an owner accepts the proposal', async () => {
	vi.mocked(decideHoursReq).mockResolvedValue(undefined);
	const client = new QueryClient();
	render(<QueryClientProvider client={client}><HoursNotification item={{ ...item,
		status: 'pending', proposed: '8.5', reason: 'Интеграция', review_id: 20,
		can_dispute: false, can_decide: true, project_hours: '15', proposed_project_hours: '18.5',
		project_budget: '1500', proposed_project_budget: '1850'
	}} /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Отчёты — Часы оспорены — ожидается решение OWNER' }));
	await waitFor(() => expect(screen.getByText('Часы: 15,00 → 18,50 ч')).toBeVisible());
	expect(screen.getByText((text) => text.startsWith('Оценка стоимости:'))).toHaveTextContent('Оценка стоимости: 1 500,00 → 1 850,00');
	expect(screen.getByRole('button', { name: 'Нужна совместная встреча' })).toBeVisible();
	await userEvent.click(screen.getByRole('button', { name: 'Часы приняты' }));
	await vi.waitFor(() => expect(decideHoursReq).toHaveBeenCalledWith(10, { task_id: 1, review_id: 20, decision: 'accepted' }));
	client.clear();
});

it('keeps a failed owner decision visible for retry', async () => {
	vi.mocked(decideHoursReq).mockRejectedValue(new Error('Оценка уже изменена'));
	const client = new QueryClient();
	render(<QueryClientProvider client={client}><HoursNotification item={{ ...item,
		status: 'pending', review_id: 20, can_dispute: false, can_decide: true
	}} /></QueryClientProvider>);
	await userEvent.click(screen.getByRole('button', { name: 'Отчёты — Часы оспорены — ожидается решение OWNER' }));
	await userEvent.click(screen.getByRole('button', { name: 'Нужна совместная встреча' }));
	expect(await screen.findByText('Оценка уже изменена')).toBeVisible();
	expect(screen.getByRole('button', { name: 'Часы приняты' })).toBeVisible();
	client.clear();
});
