import { act, render, screen } from '@testing-library/react';
import { use } from 'react';
import { expect, it, vi } from 'vitest';
import ListAllTasksPage from '@/app/(other_pages)/tasks/page';
import TaskDetailsLoading from '@/app/(other_pages)/task/[id]/loading';

const request = vi.hoisted(() => ({ promise: Promise.resolve('') }));

vi.mock('@/components/ui/task/widgets/TaskList/TaskList', () => ({
	default: function TaskList() {
		return <div>{use(request.promise)}</div>;
	}
}));

it.each(['board', 'list'])(
	'shows loading until the %s request resolves',
	async (view) => {
		let resolve!: (value: string) => void;
		request.promise = new Promise<string>((done) => {
			resolve = done;
		});
		const page = await ListAllTasksPage({
			searchParams: Promise.resolve({ view, q: 'релиз' })
		});
		await act(async () => {
			render(page);
		});
		expect(screen.getByRole('status')).toHaveTextContent('Загрузка задач…');
		expect(screen.queryByText('Задачи не найдены')).not.toBeInTheDocument();
		await act(async () => {
			resolve('Загруженные задачи');
		});
		expect(screen.getByText('Загруженные задачи')).toBeInTheDocument();
		expect(screen.queryByRole('status')).not.toBeInTheDocument();
	}
);

it('resets the list boundary when filters or pagination change', async () => {
	const first = await ListAllTasksPage({
		searchParams: Promise.resolve({ q: 'релиз' })
	});
	const second = await ListAllTasksPage({
		searchParams: Promise.resolve({ q: 'релиз', offset: '100' })
	});
	expect(first.key).not.toBe(second.key);
});

it('announces task details loading as a busy region', () => {
	render(<TaskDetailsLoading />);
	expect(
		screen.getByRole('region', { name: 'Загрузка задачи' })
	).toHaveAttribute('aria-busy', 'true');
	expect(screen.getByRole('status')).toHaveTextContent('Загрузка задачи…');
});
