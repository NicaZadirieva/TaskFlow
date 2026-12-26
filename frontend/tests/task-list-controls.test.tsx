import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import TaskListControls from '@/components/ui/task/entities/TaskListControls';
import { parseFilters, filtersToSearchParams } from '@/lib/taskFiltersUrl';
import { toTaskApiSearch } from '@/api/requests/task/get_tasks/toTaskApiSearch';

const navigation = vi.hoisted(() => ({ push: vi.fn(), search: '' }));
vi.mock('next/navigation', () => ({
	useRouter: () => navigation,
	usePathname: () => '/tasks',
	useSearchParams: () => new URLSearchParams(navigation.search)
}));

beforeEach(() => {
	navigation.push.mockReset();
	navigation.search = 'priority=high&tag=2&sortBy=due_date&offset=100';
});

it('keeps navigation in the header and filters in the page', () => {
	const { rerender } = render(<TaskListControls variant="header" total={200} />);
	expect(screen.getByRole('searchbox', { name: 'Поиск задач' })).toBeInTheDocument();
	expect(screen.getByText('Drag & Drop')).toBeInTheDocument();
	expect(screen.getByTitle('2')).toBeInTheDocument();
	expect(screen.queryByRole('button', { name: 'Сбросить фильтры' })).not.toBeInTheDocument();
	rerender(<TaskListControls variant="filters" />);
	expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
	expect(screen.getByRole('button', { name: 'Сбросить фильтры' })).toBeInTheDocument();
});

it('keeps explicit IDs on pagination and clears them when opening all tasks', async () => {
	navigation.search = 'ids=11,22&view=list&limit=10';
	render(<TaskListControls total={22} />);
	expect(screen.queryByRole('searchbox')).not.toBeInTheDocument();
	await userEvent.click(screen.getByTitle('2'));
	const params = new URL(navigation.push.mock.calls[0][0], 'http://localhost').searchParams;
	expect(params.get('ids')).toBe('11,22');
	expect(params.get('offset')).toBe('10');
	await userEvent.click(screen.getByRole('button', { name: 'Все задачи' }));
	expect(navigation.push).toHaveBeenLastCalledWith('/tasks?view=list', { scroll: false });
});

it('preserves filters, sorting and offset when switching to the list', async () => {
	render(<TaskListControls />);
	await userEvent.click(screen.getByText('Список'));
	const params = new URL(navigation.push.mock.calls[0][0], 'http://localhost')
		.searchParams;
	expect(params.get('view')).toBe('list');
	expect(params.get('priority')).toBe('high');
	expect(params.get('tag')).toBe('2');
	expect(params.get('sortBy')).toBe('due_date');
	expect(params.get('offset')).toBe('100');
});

it('keeps the drag view when changing filters', async () => {
	navigation.search = 'view=drag';
	render(<TaskListControls />);
	await userEvent.type(screen.getByRole('searchbox', { name: 'Поиск задач' }), 'релиз{Enter}');
	const params = new URL(navigation.push.mock.calls[0][0], 'http://localhost').searchParams;
	expect(params.get('view')).toBe('drag');
	expect(params.get('q')).toBe('релиз');
});

it('resets filters and sorting while keeping the list view', async () => {
	navigation.search += '&view=list';
	render(<TaskListControls />);
	await userEvent.click(
		screen.getByRole('button', { name: 'Сбросить фильтры' })
	);
	expect(navigation.push).toHaveBeenCalledWith('/tasks?view=list', {
		scroll: false
	});
});

it('maps repeated filters and sorting to the backend contract', () => {
	const params = toTaskApiSearch(
		new URLSearchParams(
			'tag=2&tag=3&user=5&sortBy=priority&sortOrder=asc&status=OPEN&view=list'
		)
	);
	expect(params.getAll('tag_ids')).toEqual(['2', '3']);
	expect(params.getAll('user_ids')).toEqual(['5']);
	expect(params.get('sort_by')).toBe('priority');
	expect(params.get('sort_order')).toBe('asc');
	expect(params.get('status')).toBe('OPEN');
	expect(params.has('view')).toBe(false);
	expect(params.has('sortBy')).toBe(false);
});

it('searches from the first page while preserving filters and view', async () => {
	navigation.search += '&view=list';
	render(<TaskListControls total={250} />);
	await userEvent.type(screen.getByRole('searchbox', { name: 'Поиск задач' }), '  релиз{Enter}');
	const params = new URL(navigation.push.mock.calls[0][0], 'http://localhost').searchParams;
	expect(params.get('q')).toBe('релиз');
	expect(params.has('offset')).toBe(false);
	expect(params.get('priority')).toBe('high');
	expect(params.get('view')).toBe('list');
});

it('keeps search and filters when changing pages', async () => {
	navigation.search = 'q=release&priority=high&limit=10&view=list';
	render(<TaskListControls total={25} />);
	await userEvent.click(screen.getByTitle('2'));
	const params = new URL(navigation.push.mock.calls[0][0], 'http://localhost').searchParams;
	expect(params.get('offset')).toBe('10');
	expect(params.get('limit')).toBe('10');
	expect(params.get('q')).toBe('release');
	expect(params.get('view')).toBe('list');
});

it('clears search and resets pagination without losing filters', async () => {
	navigation.search = 'q=release&priority=high&offset=100';
	render(<TaskListControls total={250} />);
	await userEvent.click(screen.getByRole('button', { name: 'close-circle' }));
	const params = new URL(navigation.push.mock.calls[0][0], 'http://localhost').searchParams;
	expect(params.has('q')).toBe(false);
	expect(params.has('offset')).toBe(false);
	expect(params.get('priority')).toBe('high');
});

it('round trips search and bounds page size to the API limits', () => {
	const filters = parseFilters(new URLSearchParams('q=  релиз  &limit=0'));
	expect(filters.limit).toBe(100);
	expect(filtersToSearchParams(filters).get('q')).toBe('релиз');
	expect(parseFilters(new URLSearchParams('limit=900')).limit).toBe(500);
});
