import { render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import TaskFilters from '@/app/(other_pages)/tasks/TaskFilters';
import { TenantRole } from '@/api/types/user.types';

const state = vi.hoisted(() => ({ ids: undefined as number[] | undefined }));
vi.mock('@/hooks/useTaskFilters', () => ({
	useTaskFilters: () => ({ filters: { ids: state.ids } })
}));
vi.mock('@/components/ui/task/entities/TaskListControls', () => ({
	default: ({ children }: { children: React.ReactNode }) => <div>Управление{children}</div>
}));
vi.mock('@/components/ui/task/entities/PriorityTaskFilter', () => ({ default: () => <span>Приоритет</span> }));
vi.mock('@/components/ui/task/entities/StatusTaskFilter', () => ({ default: () => <span>Статус</span> }));
vi.mock('@/components/ui/task/entities/TagsFilter', () => ({ default: () => <span>Теги</span> }));
vi.mock('@/components/ui/task/entities/AssigneesFilter', () => ({ default: () => <span>Исполнители</span> }));
vi.mock('@/components/ui/task/entities/DeadlineFilter', () => ({ default: () => <span>Дедлайн</span> }));

it('updates filters in place when switching to and from a selected task report', () => {
	state.ids = undefined;
	const view = render(<TaskFilters role={TenantRole.OWNER} assignees={[]} tags={[]} />);
	expect(screen.getByText('Приоритет')).toBeInTheDocument();
	state.ids = [1, 2];
	view.rerender(<TaskFilters role={TenantRole.OWNER} assignees={[]} tags={[]} />);
	expect(screen.queryByText('Приоритет')).not.toBeInTheDocument();
	expect(screen.getByText('Управление')).toBeInTheDocument();
	state.ids = undefined;
	view.rerender(<TaskFilters role={TenantRole.OWNER} assignees={[]} tags={[]} />);
	expect(screen.getByText('Приоритет')).toBeInTheDocument();
});
