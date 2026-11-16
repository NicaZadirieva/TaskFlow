import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import TaskActivity from '@/components/ui/task/widgets/TaskActivity/TaskActivity';
import getTaskActivity from '@/api/requests/task/get_activity/client/req';
import addTaskComment from '@/api/requests/task/add_comment/client/req';

vi.mock('@/api/requests/task/get_activity/client/req');
vi.mock('@/api/requests/task/add_comment/client/req');

beforeEach(() => { vi.resetAllMocks(); vi.mocked(getTaskActivity).mockResolvedValue([]) });

it('shows separate status and assignment histories with actor and reason', async () => {
	vi.mocked(getTaskActivity).mockResolvedValue([
		{ id: 1, actor_id: 7, actor_name: 'Анна', created_at: '2026-11-16T09:00:00Z', kind: 'status', details: { from: 'OPEN', to: 'IN_PROGRESS' } },
		{ id: 2, actor_id: 7, actor_name: 'Анна', created_at: '2026-11-16T10:00:00Z', kind: 'removed', details: { user_id: 9, role: 'DEV', reason: 'Отпуск' } }
	]);
	const user = userEvent.setup();
	render(<TaskActivity taskId={1} />);
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledWith(1));
	await user.click(screen.getByRole('tab', { name: 'История статусов' }));
	expect(await screen.findByText('Открыта → В работе')).toBeVisible();
	await user.click(screen.getByRole('tab', { name: 'История исполнителей' }));
	expect(await screen.findByText('Снят исполнитель: #9 (DEV) — Отпуск')).toBeVisible();
});

it('submits a trimmed comment and reloads activity', async () => {
	vi.mocked(addTaskComment).mockResolvedValue();
	const user = userEvent.setup();
	render(<TaskActivity taskId={5} />);
	const button = screen.getByRole('button', { name: 'Отправить комментарий' });
	expect(button).toBeDisabled();
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledTimes(1));
	await user.type(screen.getByRole('textbox', { name: 'Комментарий' }), '  Готово  ');
	await user.click(button);
	await waitFor(() => expect(addTaskComment).toHaveBeenCalledWith(5, 'Готово'));
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledTimes(2));
	expect(screen.getByRole('textbox', { name: 'Комментарий' })).toHaveValue('');
});

it('preserves comment text after a failed submission', async () => {
	vi.mocked(addTaskComment).mockRejectedValue(new Error('Нет доступа'));
	const user = userEvent.setup();
	render(<TaskActivity taskId={5} />);
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledTimes(1));
	await user.type(screen.getByRole('textbox', { name: 'Комментарий' }), 'Вопрос');
	await user.click(screen.getByRole('button', { name: 'Отправить комментарий' }));
	expect(await screen.findByText('Нет доступа')).toBeVisible();
	expect(screen.getByRole('textbox', { name: 'Комментарий' })).toHaveValue('Вопрос');
});
