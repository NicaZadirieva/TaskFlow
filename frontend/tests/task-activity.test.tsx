import {
	fireEvent,
	render as rtlRender,
	screen,
	waitFor
} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import TaskActivity from '@/components/ui/task/features/TaskActivity';
import getTaskActivity from '@/api/requests/task/get_activity/client/req';
import addTaskComment from '@/api/requests/task/add_comment/client/req';
import permitHoursEdit from '@/api/requests/executor/permit_hours_edit/client/req';
import correctHoursEntry from '@/api/requests/executor/correct_hours_entry/client/req';

vi.mock('@/api/requests/task/get_activity/client/req');
vi.mock('@/api/requests/task/add_comment/client/req');
vi.mock('@/api/requests/executor/permit_hours_edit/client/req');
vi.mock('@/api/requests/executor/correct_hours_entry/client/req');
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactElement } from 'react';

function render(ui: ReactElement) {
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } }
	});
	return rtlRender(
		<QueryClientProvider client={client}>{ui}</QueryClientProvider>
	);
}

beforeEach(() => {
	vi.resetAllMocks();
	vi.mocked(getTaskActivity).mockResolvedValue([]);
});

it('lets an owner grant correction of a history entry', async () => {
	vi.mocked(getTaskActivity).mockResolvedValue([
		{
			id: 8,
			actor_id: 7,
			actor_name: 'Анна',
			created_at: '2026-11-16T09:00:00Z',
			kind: 'hours_added',
			details: { hours: '2.00', user_id: 7 },
			can_allow_hours_edit: true
		}
	]);
	const user = userEvent.setup();
	render(<TaskActivity taskId={1} />);
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledWith(1));
	await waitFor(() =>
		expect(document.querySelector('.ant-spin-blur')).toBeNull()
	);
	await user.click(screen.getByRole('tab', { name: 'История' }));
	await user.click(
		await screen.findByRole('button', { name: 'Разрешить исправление часов' })
	);
	await waitFor(() => expect(permitHoursEdit).toHaveBeenCalledWith(1, 8));
});

it('lets the approved assignee save corrected hours', async () => {
	vi.mocked(getTaskActivity).mockResolvedValue([
		{
			id: 8,
			actor_id: 7,
			actor_name: 'Анна',
			created_at: '2026-11-16T09:00:00Z',
			kind: 'hours_added',
			details: {
				hours: '2.00',
				user_id: 7,
				edit_allowed: true,
				local_started_at: '2026-11-16T09:00:00'
			},
			can_edit_hours: true
		}
	]);
	const user = userEvent.setup();
	render(<TaskActivity taskId={1} />);
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledWith(1));
	await waitFor(() =>
		expect(document.querySelector('.ant-spin-blur')).toBeNull()
	);
	await user.click(screen.getByRole('tab', { name: 'История' }));
	await user.click(
		await screen.findByRole('button', { name: 'Поправить часы' })
	);
	const start = screen.getByLabelText(
		'Дата и время начала работы (местное время)'
	);
	expect(start).toHaveValue('2026-11-16T09:00');
	fireEvent.change(start, { target: { value: '' } });
	expect(screen.getByRole('button', { name: 'Сохранить' })).toBeDisabled();
	fireEvent.change(start, { target: { value: '2026-11-17T10:30' } });
	const input = screen.getByRole('spinbutton', {
		name: 'Исправленное количество часов'
	});
	await user.clear(input);
	await user.type(input, '1.5');
	await user.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() =>
		expect(correctHoursEntry).toHaveBeenCalledWith(
			1,
			8,
			1.5,
			'2026-11-17T10:30'
		)
	);
});

it('shows status and assignment events together in history with actor and reason', async () => {
	vi.mocked(getTaskActivity).mockResolvedValue([
		{
			id: 1,
			actor_id: 7,
			actor_name: 'Анна',
			created_at: '2026-11-16T09:00:00Z',
			kind: 'status',
			details: { from: 'OPEN', to: 'IN_PROGRESS' }
		},
		{
			id: 2,
			actor_id: 7,
			actor_name: 'Анна',
			created_at: '2026-11-16T10:00:00Z',
			kind: 'removed',
			details: { user_id: 9, role: 'DEV', reason: 'Отпуск' }
		}
	]);
	const user = userEvent.setup();
	render(<TaskActivity taskId={1} />);
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledWith(1));
	await waitFor(() =>
		expect(document.querySelector('.ant-spin-blur')).toBeNull()
	);
	await user.click(screen.getByRole('tab', { name: 'История' }));
	expect(await screen.findByText('Открыта → В работе')).toBeVisible();
	expect(
		screen.queryByRole('button', { name: 'Поправить часы' })
	).not.toBeInTheDocument();
	expect(
		await screen.findByText('Снят исполнитель: #9 (DEV) — Отпуск')
	).toBeVisible();
});

it('submits a trimmed comment and reloads activity', async () => {
	vi.mocked(addTaskComment).mockResolvedValue();
	const user = userEvent.setup();
	render(<TaskActivity taskId={5} />);
	const button = screen.getByRole('button', { name: 'Отправить комментарий' });
	expect(button).toBeDisabled();
	await waitFor(() => expect(getTaskActivity).toHaveBeenCalledTimes(1));
	await user.type(
		screen.getByRole('textbox', { name: 'Комментарий' }),
		'  Готово  '
	);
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
	await user.type(
		screen.getByRole('textbox', { name: 'Комментарий' }),
		'Вопрос'
	);
	await user.click(
		screen.getByRole('button', { name: 'Отправить комментарий' })
	);
	expect(await screen.findByText('Нет доступа')).toBeVisible();
	expect(screen.getByRole('textbox', { name: 'Комментарий' })).toHaveValue(
		'Вопрос'
	);
});
