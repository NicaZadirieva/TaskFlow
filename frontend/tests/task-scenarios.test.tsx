import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ConfigProvider } from 'antd';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import TasksInKanban from '@/components/ui/task/entities/TasksInKanban';
import TasksInRow from '@/components/ui/task/entities/TasksInRow';
import StatusTaskFilter from '@/components/ui/task/entities/StatusTaskFilter';
import StatusTag from '@/components/ui/shared/StatusTag';
import updateTaskStatus from '@/api/requests/task/update_status/client/req';
import getTasks from '@/api/requests/task/get_tasks/client/req';
import getUsers from '@/api/requests/user/get_users/client/get_users.req';
import createExecutor from '@/api/requests/executor/create/client/create.req';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import type { TaskOut } from '@/api/dto/task/get_tasks/TaskOut';
import { TenantRole } from '@/api/types/user.types';
import { TenantRole as UserRole } from '@/entities/user.interface';
import type { Priority } from '@/entities/task.interface';

const navigation = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }));
vi.mock('next/navigation', () => ({
	useRouter: () => navigation,
	usePathname: () => '/tasks',
	useSearchParams: () => new URLSearchParams()
}));
vi.mock('@/api/requests/task/get_tasks/client/req');
vi.mock('@/api/requests/user/get_users/client/get_users.req');
vi.mock('@/api/requests/executor/create/client/create.req');
vi.mock('@/api/requests/task/update_status/client/req');

const specialist = {
	id: 2,
	name: 'Анна Тестовая',
	login: 'anna',
	email: 'anna@example.test',
	role: UserRole.TEAM,
	isActive: true,
	hourlyRate: 1500
};

it('keeps status read-only without change permission', () => {
	render(<StatusTag status="DONE" />);
	expect(screen.queryByRole('combobox')).not.toBeInTheDocument();
	expect(screen.getByText('done')).toBeInTheDocument();
});

it('allows returning a completed task to OPEN through the status tag', async () => {
	const onChange = vi.fn();
	render(<ConfigProvider virtual={false}><StatusTag status="DONE" onChange={onChange} /></ConfigProvider>);
	await userEvent.click(screen.getByRole('combobox'));
	await userEvent.click(await screen.findByText('OPEN'));
	expect(onChange).toHaveBeenCalledWith('OPEN', expect.anything());
});

function task(overrides: Partial<TaskOut> = {}): TaskOut {
	return {
		id: 1,
		version: 3,
		tenant_id: 1,
		title: 'Тестовая задача',
		status: 'OPEN',
		priority: 'medium',
		created_at: '2026-11-16T09:00:00Z',
		created_by: 1,
		estimated_hours: '8',
		estimated_budget: '12000',
		executors_estimated_hours: '8',
		executors_estimated_budget: '12000',
		tags: [],
		executors: [],
		overdue_days: 0,
		...overrides
	};
}

function renderBoard(items: TaskOut[], role = TenantRole.CLIENT, list = false) {
	const TasksView = list ? TasksInRow : TasksInKanban;
	const client = new QueryClient({
		defaultOptions: {
			queries: { retry: false, staleTime: Infinity },
			mutations: { retry: false }
		}
	});
	vi.mocked(getTasks).mockResolvedValue({
		items,
		total: items.length,
		limit: 50,
		offset: 0
	});
	return render(
		<QueryClientProvider client={client}>
			<ConfigProvider virtual={false}>
				<StatusTaskFilter role={role} />
				<TasksView
					currentUser={{ user_id: 1, tenant_id: 1, tenant_slug: 'acme', role }}
					initialTasks={items.map(fromTaskOut)}
					initialUsers={[specialist]}
					search=""
				/>
			</ConfigProvider>
		</QueryClientProvider>
	);
}

beforeEach(() => {
	vi.mocked(getUsers).mockResolvedValue({
		users: [{ ...specialist, role: TenantRole.TEAM }]
	});
});

describe('task visibility by role', () => {
	it.each([TenantRole.CLIENT, TenantRole.OWNER, TenantRole.TEAM])(
		'preserves role visibility in list view for %s',
		(role) => {
			renderBoard([
				task({ title: 'Открытая задача', status: 'OPEN' }),
				task({ id: 2, title: 'Задача бэклога', status: 'BACKLOG' })
			], role, true);
			expect(screen.getByText('Открытая задача')).toBeVisible();
			if (role === TenantRole.CLIENT) {
				expect(screen.queryByText('Задача бэклога')).not.toBeInTheDocument();
			} else {
				expect(screen.getByText('Задача бэклога')).toBeVisible();
			}
		}
	);
	it.each([TenantRole.CLIENT, TenantRole.OWNER, TenantRole.TEAM])(
		'shows the permitted statuses and filter options for %s',
		async (role) => {
			const user = userEvent.setup();
			const statuses = ['OPEN', 'IN_PROGRESS', 'DONE', 'BACKLOG'] as const;
			renderBoard(
				statuses.map((status, index) =>
					task({ id: index + 1, title: `Задача ${status}`, status })
				),
				role
			);
			const isClient = role === TenantRole.CLIENT;
			const labels = ['OPEN', 'in progress', 'done'];
			if (!isClient) {
				labels.push('BACKLOG');
			}
			for (const label of labels) {
				expect(screen.getByText(label, { exact: true })).toBeVisible();
			}
			if (isClient) {
				expect(screen.queryByText('Задача BACKLOG')).not.toBeInTheDocument();
				expect(screen.getByText('Вы не можете создавать задачи')).toBeVisible();
				expect(
					screen.getByText('Бэклог скрыт.', { exact: false })
				).toBeVisible();
			} else {
				expect(
					screen.queryByText('Вы не можете создавать задачи')
				).not.toBeInTheDocument();
			}
			await user.click(screen.getByRole('combobox', { name: '' }));
			const options = screen.getAllByRole('option');
			expect(options.map((option) => option.textContent)).toEqual(
				isClient
					? statuses.filter((status) => status !== 'BACKLOG')
					: [...statuses]
			);
			await user.click(
				screen.getByText('IN_PROGRESS', { exact: true, selector: 'span' })
			);
			expect(navigation.push).toHaveBeenCalledWith(
				expect.stringContaining('status=IN_PROGRESS'),
				{ scroll: false }
			);
		}
	);
});

describe.each([false, true])('card status changes (list=%s)', (list) => {
	const assignment = {
		id: 10,
		user_id: 1,
		name: 'Исполнитель',
		login: 'executor',
		email: 'executor@example.test',
		role_in_task: 'Backend',
		is_active: true,
		removed: false
	};

	it.each([TenantRole.OWNER, TenantRole.TEAM])('saves status for %s and updates the card', async (role) => {
		const initial = task({ executors: role === TenantRole.TEAM ? [assignment] : [] });
		renderBoard([initial], role, list);
		vi.mocked(updateTaskStatus).mockResolvedValue(4);
		vi.mocked(getTasks).mockResolvedValue({ items: [{ ...initial, status: 'DONE', version: 4 }], total: 1, limit: 50, offset: 0 });
		await userEvent.click(screen.getByRole('combobox', { name: 'Изменить статус задачи' }));
		await userEvent.click(await screen.findByText('done'));
		await waitFor(() => expect(updateTaskStatus).toHaveBeenCalledWith(1, 3, 'DONE'));
		await waitFor(() => expect(screen.getByText('done', { selector: '.ant-select-content .ant-tag' })).toBeVisible());
	});

	it.each([
		[TenantRole.CLIENT, true, false],
		[TenantRole.TEAM, false, false],
		[TenantRole.TEAM, true, true]
	] as const)('keeps status read-only for %s (active=%s, removed=%s)', (role, active, removed) => {
		renderBoard([task({ executors: [{ ...assignment, is_active: active, removed }] })], role, list);
		expect(screen.queryByRole('combobox', { name: 'Изменить статус задачи' })).not.toBeInTheDocument();
	});

	it('preserves the current status when saving fails', async () => {
		renderBoard([task()], TenantRole.OWNER, list);
		vi.mocked(updateTaskStatus).mockRejectedValue(new Error('Конфликт версии'));
		await userEvent.click(screen.getByRole('combobox', { name: 'Изменить статус задачи' }));
		await userEvent.click(await screen.findByText('done'));
		await waitFor(() => expect(screen.getByText('Конфликт версии')).toBeVisible());
		expect(screen.getByText('OPEN', { selector: '.ant-select-content .ant-tag' })).toBeVisible();
	});
});

describe('OWNER assignment', () => {
	it('validates the user, submits the assignment and shows the refreshed assignee', async () => {
		const user = userEvent.setup();
		const initial = task();
		renderBoard([initial], TenantRole.OWNER);
		const executor = {
			id: 10,
			user_id: specialist.id,
			name: specialist.name,
			login: specialist.login,
			email: specialist.email,
			role_in_task: 'Backend',
			hours: 2,
			planned: 5,
			hourly_rate: 1500,
			is_active: true,
			removed: false
		};
		vi.mocked(createExecutor).mockImplementation(async () => {
			vi.mocked(getTasks).mockResolvedValue({
				items: [{ ...initial, version: 4, executors: [executor] }],
				total: 1,
				limit: 50,
				offset: 0
			});
			return { ...executor, user_name: specialist.name };
		});
		await user.click(screen.getByRole('button', { name: 'plus добавить' }));
		const dialog = within(await screen.findByRole('dialog'));
		await user.click(dialog.getByRole('button', { name: 'plus Добавить' }));
		expect(await dialog.findByText('Выберите пользователя')).toBeVisible();
		expect(createExecutor).not.toHaveBeenCalled();
		await user.click(dialog.getByLabelText('Пользователь'));
		await user.click(
			screen.getByText(specialist.name, {
				exact: true,
				selector: '.ant-select-item-option-content'
			})
		);
		for (const [label, value] of [
			['Факт, ч', '2'],
			['План, ч', '5']
		]) {
			await user.clear(dialog.getByLabelText(label));
			await user.type(dialog.getByLabelText(label), value);
		}
		await user.click(dialog.getByRole('button', { name: 'plus Добавить' }));
		await waitFor(() =>
			expect(createExecutor).toHaveBeenCalledWith({
				task_id: 1,
				login: 'anna',
				role_in_task: 'Backend',
				hours: 2,
				planned: 5,
				hourly_rate: 1500,
				version: 3
			})
		);
		await waitFor(() =>
			expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
		);
		expect(
			await screen.findByText(specialist.name, { exact: true })
		).toBeVisible();
		expect(screen.getByText('Backend', { exact: true })).toBeVisible();
		expect(getTasks).toHaveBeenCalled();
	}, 20_000);
});

describe('task priority highlighting', () => {
	it.each<[Priority, string, string]>([
		['critical', 'error', 'high'],
		['high', 'warning', 'high'],
		['medium', 'processing', 'medium'],
		['low', 'default', 'low']
	])('renders %s tasks with the %s indicator', (priority, status, label) => {
		const { container } = renderBoard([task({ priority })]);
		const indicator = container.querySelector('.ant-badge-status-dot');
		expect(indicator).toHaveClass(`ant-badge-status-${status}`);
		expect(screen.getByText(label, { exact: true })).toBeVisible();
	});
});

describe('TEAM assignments', () => {
	it('shows only zero without an executor layout when no executors exist', () => {
		const { container } = renderBoard([task()], TenantRole.TEAM);
		expect(screen.getByLabelText('Количество исполнителей')).toHaveTextContent('0');
		expect(screen.queryByText('Исполнители')).not.toBeInTheDocument();
		expect(screen.queryByText('Нет исполнителей')).not.toBeInTheDocument();
		expect(container.querySelector('.ant-descriptions')).toBeNull();
	});

	it('shows active and removed assignees inline without editing controls', () => {
		renderBoard(
			[
				task({
					executors: [false, false, true].map((removed, index) => ({
						id: index + 10,
						user_id: index + 1,
						name: index === 0 ? 'Current user' : removed ? 'Removed specialist' : specialist.name,
						login: `specialist${index}`,
						email: `specialist${index}@example.test`,
						role_in_task: 'Backend',
						hours: 2,
						planned: 5,
						hourly_rate: 1500,
						is_active: true,
						removed
					}))
				})
			],
			TenantRole.TEAM
		);
		expect(screen.getByText(specialist.name)).toBeVisible();
		expect(screen.getByText('Removed specialist')).toBeVisible();
		expect(screen.getByText('Current user')).toBeVisible();
		expect(
			screen.queryByRole('button', { name: 'plus добавить' })
		).not.toBeInTheDocument();
		expect(
			screen.queryByRole('button', { name: 'delete' })
		).not.toBeInTheDocument();
		expect(
			screen.queryByRole('button', { name: 'undo' })
		).not.toBeInTheDocument();
		expect(screen.getAllByText('Назначен')).toHaveLength(2);
		expect(screen.getByText('Снят с задачи')).toBeVisible();
		expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
		expect(screen.queryByRole('button', { name: 'Смотреть исполнителей' })).not.toBeInTheDocument();
		expect(createExecutor).not.toHaveBeenCalled();

	});
});


it.each([false, true])('opens a task from its card while preserving controls (list=%s)', async (list) => {
	navigation.push.mockClear();
	renderBoard([task({ project_id: 7 })], TenantRole.OWNER, list);
	const title = screen.getByRole('link', { name: 'Тестовая задача' });
	expect(title).toHaveAttribute('href', '/task/1');
	const card = title.closest('.ant-card')!;
	fireEvent.click(within(card as HTMLElement).getByRole('combobox'));
	expect(navigation.push).not.toHaveBeenCalled();
	expect(within(card as HTMLElement).getByRole('link', { name: 'К проекту' })).toHaveAttribute('href', '/projects/7');
	fireEvent.click(within(card as HTMLElement).getByRole('button', { name: /Изображения/ }));
	expect(navigation.push).not.toHaveBeenCalled();
	fireEvent.click(card);
	expect(navigation.push).toHaveBeenCalledExactlyOnceWith('/task/1');
});


it.each([false, true])('opens tasks filtered by a card tag without opening the task (list=%s)', (list) => {
	navigation.push.mockClear();
	renderBoard([task({ tags: [{ id: 42, tenant_id: 1, name: 'Релиз' }] })], TenantRole.OWNER, list);
	const tag = screen.getByRole('link', { name: 'Релиз' });
	fireEvent.click(tag);
	expect(navigation.push).toHaveBeenCalledExactlyOnceWith('/tasks?tag=42');
	navigation.push.mockClear();
	fireEvent.keyDown(tag, { key: 'Enter' });
	expect(navigation.push).toHaveBeenCalledExactlyOnceWith('/tasks?tag=42');
});
