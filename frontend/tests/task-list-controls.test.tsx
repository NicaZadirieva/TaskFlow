import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import TaskListControls from '@/components/ui/task/features/TaskListControls/TaskListControls';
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
