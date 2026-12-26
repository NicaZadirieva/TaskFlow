import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import TaskDragCard from '@/components/ui/task/features/TaskDragCard';
import type { Task } from '@/entities/task.interface';

const actions = vi.hoisted(() => ({
	remove: vi.fn().mockResolvedValue(undefined),
	reassign: vi.fn()
}));
vi.mock('@/hooks/useRemoveAssignee', () => ({
	useRemoveAssignee: () => ({ mutateAsync: actions.remove, isPending: false })
}));
vi.mock('@/hooks/useReassignAssignee', () => ({
	useReassignAssignee: () => ({ mutate: actions.reassign, isPending: false })
}));
vi.mock('@/components/ui/assignees/features/RemoveAssigneeModal', () => ({
	default: ({
		assignee,
		onRemove
	}: {
		assignee: object;
		onRemove: (value: object) => void;
	}) => (
		<button onClick={() => onRemove({ ...assignee, removeReason: 'отпуск' })}>
			Подтвердить снятие
		</button>
	)
}));

const active = {
	id: 10,
	userId: 2,
	userName: 'Анна',
	login: 'anna',
	roleInTask: 'Разработчик',
	isActive: true
};
const removed = {
	...active,
	id: 11,
	userId: 3,
	userName: 'Мария',
	removed: true,
	removeReason: 'отпуск'
};
const task = {
	id: 1,
	title: 'Задача',
	status: 'OPEN',
	priority: 'medium',
	assignees: [active, removed],
	hours: {},
	budget: {},
	executorsHours: {},
	executorsBudget: {},
	tags: []
} as unknown as Task;

describe('исполнители карточки', () => {
	it('показывает владельцу действия для каждого назначения', () => {
		const onOpen = vi.fn();
		render(<TaskDragCard task={task} canManageAssignees onOpen={onOpen} />);
		fireEvent.click(
			screen.getByRole('button', { name: 'Снять с задачи: Анна' })
		);
		fireEvent.click(screen.getByRole('button', { name: 'Подтвердить снятие' }));
		expect(actions.remove).toHaveBeenCalledWith(
			expect.objectContaining({ id: 10, removeReason: 'отпуск' })
		);
		fireEvent.click(
			screen.getByRole('button', { name: 'Повторно назначить: Мария' })
		);
		expect(actions.reassign).toHaveBeenCalledWith(removed);
		expect(onOpen).not.toHaveBeenCalled();
	});

	it('не показывает действия без права управления', () => {
		render(<TaskDragCard task={task} />);
		expect(screen.getByText('Мария')).toBeInTheDocument();
		expect(
			screen.queryByRole('button', {
				name: /Снять с задачи:|Повторно назначить:/
			})
		).not.toBeInTheDocument();
	});

	it('показывает причину снятия при фокусе на отметке', async () => {
		render(<TaskDragCard task={task} />);
		fireEvent.focus(screen.getByText('Снят с задачи'));
		expect(await screen.findByRole('tooltip')).toHaveTextContent('отпуск');
	});
});
