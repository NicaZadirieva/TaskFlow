import { render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import TaskHeaderControls from '@/app/(other_pages)/TaskHeaderControls';
import TaskLoadingProvider from '@/app/(other_pages)/TaskLoadingContext';
import TaskResultsLoading from '@/app/(other_pages)/tasks/TaskResultsLoading';
import TaskFiltersSkeleton from '@/app/(other_pages)/tasks/TaskFiltersSkeleton';
import TaskHeaderSkeleton from '@/app/(other_pages)/TaskHeaderSkeleton';
import SkeletonSlot from '@/components/ui/shared/SkeletonSlot';

const state = vi.hoisted(() => ({ pending: true }));
vi.mock('@tanstack/react-query', () => ({
	useQuery: () => ({ isPending: state.pending, data: state.pending ? undefined : { total: 5 } })
}));
vi.mock('next/navigation', () => ({ useSearchParams: () => new URLSearchParams() }));
vi.mock('@/hooks/useTaskFilters', () => ({
	useTaskFilters: () => ({ filters: { ids: undefined, q: '', status: [], priority: [], tag_ids: [], user_ids: [], deadline: [], sort_by: 'created_at', sort_order: 'desc', limit: 10, offset: 0 } })
}));
vi.mock('@/components/ui/task/entities/TaskListControls', () => ({
	default: ({ loading }: { loading: boolean }) => loading ? <div role="status" aria-label="Загрузка шапки задач" /> : <div>Элементы шапки</div>
}));
vi.mock('@/components/ui/task/widgets/TaskLoading', () => ({
	default: () => <div>Загрузка списка</div>
}));

it('shows skeletons during the header request and task result loading', async () => {
	state.pending = true;
	const view = render(
		<TaskLoadingProvider>
			<TaskHeaderControls>Уведомления</TaskHeaderControls>
		</TaskLoadingProvider>
	);
	expect(screen.getByRole('status', { name: 'Загрузка шапки задач' })).toBeInTheDocument();
	state.pending = false;
	view.rerender(<TaskLoadingProvider><TaskHeaderControls>Уведомления</TaskHeaderControls></TaskLoadingProvider>);
	expect(screen.getByText('Элементы шапки')).toBeInTheDocument();
	view.rerender(<TaskLoadingProvider><TaskHeaderControls>Уведомления</TaskHeaderControls><TaskResultsLoading /></TaskLoadingProvider>);
	await waitFor(() => expect(screen.getByRole('status', { name: 'Загрузка шапки задач' })).toBeInTheDocument());
	view.rerender(<TaskLoadingProvider><TaskHeaderControls>Уведомления</TaskHeaderControls></TaskLoadingProvider>);
	await waitFor(() => expect(screen.getByText('Элементы шапки')).toBeInTheDocument());
});

it('preserves the original control while displaying its skeleton', () => {
	const view = render(<SkeletonSlot loading={false}><button>Фильтр</button></SkeletonSlot>);
	const original = screen.getByRole('button', { name: 'Фильтр' });
	view.rerender(<SkeletonSlot loading><button>Фильтр</button></SkeletonSlot>);
	expect(screen.getByText('Фильтр')).toBe(original);
	expect(original.parentElement).toHaveAttribute('inert');
	expect(view.container.querySelector('.ant-skeleton-element')).toBeInTheDocument();
	view.rerender(<SkeletonSlot loading={false}><button>Фильтр</button></SkeletonSlot>);
	expect(screen.getByRole('button', { name: 'Фильтр' })).toBe(original);
});

it('shows all header controls in the suspense fallback', () => {
	render(<TaskHeaderSkeleton />);
	expect(screen.getByRole('status', { name: 'Загрузка шапки задач' }).querySelectorAll('.ant-skeleton-element')).toHaveLength(9);
});

it('reserves a separate skeleton for every visible filter', () => {
	const view = render(<TaskFiltersSkeleton />);
	expect(screen.getByRole('status', { name: 'Загрузка фильтров задач' }).querySelectorAll('.ant-skeleton-element')).toHaveLength(8);
	view.rerender(<TaskFiltersSkeleton compact />);
	expect(screen.getByRole('status', { name: 'Загрузка фильтров задач' }).querySelectorAll('.ant-skeleton-element')).toHaveLength(3);
});
