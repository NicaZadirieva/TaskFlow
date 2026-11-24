import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import TaskCreator from '@/components/ui/task/entities/TaskCreator';
import TaskEditor from '@/components/ui/task/entities/TaskEditor';
import fitEstimate from '@/api/requests/task/fit_estimate/client/req';
import createTask from '@/api/requests/task/create/client/create.req';
import updateTask from '@/api/requests/task/update_task/client/req';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import type EditTaskFormProps from '@/components/ui/task/features/EditTaskForm/EditTaskForm.props';

vi.mock('next/navigation', () => ({
	useRouter: () => ({ push: vi.fn(), refresh: vi.fn() })
}));
vi.mock('@/api/requests/task/fit_estimate/client/req');
vi.mock('@/api/requests/task/create/client/create.req');
vi.mock('@/api/requests/task/update_task/client/req');
vi.mock('@/components/ui/task/features/TaskActivity', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/ShowMetrics', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/EditTaskForm', () => ({
	default: ({ task, updateTask, saveTask }: EditTaskFormProps) => {
		if (!task) {
			return null;
		}
		return (
			<>
				<input
					placeholder="Например: Подготовить отчёт"
					value={task.title}
					onChange={(event) =>
						updateTask({ ...task, title: event.target.value })
					}
				/>
				<button onClick={() => saveTask?.(task)}>Сохранить</button>
			</>
		);
	}
}));

beforeEach(() => {
	vi.mocked(fitEstimate).mockResolvedValue({
		additions: [
			{
				user_id: 5,
				login: 'new',
				name: 'Новый исполнитель',
				email: 'new@example.test',
				role_in_task: 'Frontend',
				planned: '5',
				hours: '0',
				hourly_rate: 200,
				is_active: true
			}
		],
		planned_hours: '5',
		planned_budget: '1000',
		hours_delta: '0',
		budget_delta: '0',
		exact: true
	});
	vi.mocked(createTask).mockResolvedValue(true);
	vi.mocked(updateTask).mockResolvedValue(4);
});

it('applies and saves picked assignments from task creation', async () => {
	const client = new QueryClient({
		defaultOptions: { queries: { retry: false } }
	});
	render(
		<QueryClientProvider client={client}>
			<TaskCreator
				tagsOptions={[]}
				projectOptions={[]}
				initialUsers={[]}
				canAssign
			/>
		</QueryClientProvider>
	);
	fireEvent.change(screen.getByPlaceholderText('Например: Подготовить отчёт'), {
		target: { value: 'Новая задача' }
	});
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	fireEvent.click(
		await screen.findByRole('button', { name: 'Применить подбор' })
	);
	expect(screen.getByText('Новый исполнитель')).toBeVisible();
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() =>
		expect(createTask).toHaveBeenCalledWith(
			expect.objectContaining({
				executors: [
					expect.objectContaining({
						user_id: 5,
						hours: 0,
						planned: 5,
						hourly_rate: 200
					})
				]
			})
		)
	);
}, 20000);

it('keeps assigned hours while saving new picks from task editing', async () => {
	const task = fromTaskOut({
		id: 1,
		tenant_id: 1,
		version: 3,
		title: 'Task',
		status: 'OPEN',
		priority: 'medium',
		created_at: '2026-11-21T10:00:00Z',
		created_by: 1,
		tags: [],
		overdue_days: 0,
		executors: [
			{
				id: 10,
				user_id: 4,
				name: 'Уже назначен',
				login: 'fixed',
				email: 'fixed@example.test',
				role_in_task: 'Backend',
				planned: 3,
				hours: 2,
				hourly_rate: 100,
				is_active: true,
				removed: false
			}
		]
	});
	const client = new QueryClient();
	render(
		<QueryClientProvider client={client}>
			<TaskEditor task={task} canEdit users={[]} />
		</QueryClientProvider>
	);
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	fireEvent.click(
		await screen.findByRole('button', { name: 'Применить подбор' })
	);
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	await waitFor(() =>
		expect(updateTask).toHaveBeenCalledWith(
			expect.objectContaining({
				assignees: [
					expect.objectContaining({
						id: 10,
						userId: 4,
						hours: 2,
						planned: 3,
						hourlyRate: 100
					}),
					expect.objectContaining({ userId: 5, hours: 0, planned: 5 })
				]
			}),
			3
		)
	);
}, 20000);

it('hides fitting from users without assignment permission', () => {
	const client = new QueryClient();
	render(
		<QueryClientProvider client={client}>
			<TaskCreator tagsOptions={[]} projectOptions={[]} initialUsers={[]} />
		</QueryClientProvider>
	);
	expect(
		screen.queryByRole('button', { name: 'Подобрать исполнителей под план' })
	).not.toBeInTheDocument();
}, 20000);
