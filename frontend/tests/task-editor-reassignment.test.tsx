import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { fromExecutorOut } from '@/api/dto/task/get_tasks/mapper/fromExecutorOut';
import TaskEditor from '@/components/ui/task/entities/TaskEditor';
import type { Executor } from '@/entities/executor.interface';
import type { Task } from '@/entities/task.interface';

const actions = vi.hoisted(() => ({ remove: vi.fn(), reassign: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/hooks/useRemoveAssignee', () => ({
	useRemoveAssignee: () => ({ mutateAsync: actions.remove })
}));
vi.mock('@/hooks/useReassignAssignee', () => ({
	useReassignAssignee: () => ({ mutateAsync: actions.reassign })
}));
vi.mock('@/components/ui/task/features/EditTaskForm', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/TaskDetails', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/TaskActivity', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/TaskHeader', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/TaskReferenceMetrics', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/FitEstimate', () => ({
	default: () => null
}));
vi.mock('@/components/ui/task/features/TaskAssigneeMetrics', () => ({
	default: ({ assignees }: { assignees: Executor[] }) => (
		<div>
			План: {assignees.reduce((sum, item) => sum + (item.planned ?? 0), 0)}
		</div>
	)
}));
vi.mock('@/components/ui/assignees/features/TaskAssignees', () => ({
	default: ({
		assignees,
		undoRemove,
		showAssigneeRemoveModal
	}: {
		assignees: Executor[];
		undoRemove: (a: Executor) => void;
		showAssigneeRemoveModal: (a: Executor) => void;
	}) =>
		assignees.map((a) => (
			<button
				key={a.id}
				onClick={() => (a.removed ? undoRemove(a) : showAssigneeRemoveModal(a))}
			>
				{a.id}: {a.hours} / {a.planned} {a.removed ? 'снят' : 'назначен'}
			</button>
		))
}));
vi.mock('@/components/ui/assignees/features/DraftAssigneeDialogs', () => ({
	default: ({
		removing,
		removeAssignee
	}: {
		removing: Executor | null;
		removeAssignee: (a: Executor) => Promise<void>;
	}) =>
		removing && (
			<button
				onClick={() => void removeAssignee({ ...removing, removed: true })}
			>
				Подтвердить
			</button>
		)
}));

it('keeps accumulated hours and the plan through reassignment', async () => {
	const assignee = fromExecutorOut({
		id: 10,
		user_id: 5,
		name: 'A',
		login: 'a',
		email: 'a@example.test',
		role_in_task: 'QA',
		is_active: true,
		removed: false,
		hours: '3.00',
		planned: '2.00'
	});
	expect(assignee.hours).toBe(3);
	expect(assignee.planned).toBe(2);
	const task: Task = {
		id: 1,
		version: 1,
		title: 'Task',
		status: 'OPEN',
		priority: 'medium',
		dueDate: new Date(),
		createdAt: new Date(),
		createdBy: 1,
		overdueDays: 0,
		hours: { planned: 7 },
		budget: {},
		assignees: [assignee],
		executorsHours: {},
		executorsBudget: {}
	};
	actions.remove.mockResolvedValue({});
	actions.reassign.mockResolvedValue({ id: 11, task_id: 1, user_id: 5 });
	render(
		<QueryClientProvider client={new QueryClient()}>
			<TaskEditor task={task} canEdit users={[]} />
		</QueryClientProvider>
	);
	fireEvent.click(screen.getByRole('button', { name: '10: 3 / 2 назначен' }));
	fireEvent.click(screen.getByRole('button', { name: 'Подтвердить' }));
	await screen.findByRole('button', { name: '10: 3 / 2 снят' });
	expect(screen.getByText('План: 2')).toBeVisible();
	fireEvent.click(screen.getByRole('button', { name: '10: 3 / 2 снят' }));
	await screen.findByRole('button', { name: '11: 3 / 2 назначен' });
	expect(screen.getByText('План: 2')).toBeVisible();
	fireEvent.click(screen.getByRole('button', { name: '11: 3 / 2 назначен' }));
	fireEvent.click(screen.getByRole('button', { name: 'Подтвердить' }));
	await waitFor(() =>
		expect(actions.remove).toHaveBeenLastCalledWith(
			expect.objectContaining({ id: 11 })
		)
	);
});
