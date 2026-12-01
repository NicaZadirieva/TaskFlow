import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { ProjectTasksView } from '@/components/ui/project/widgets/ProjectTasksView';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn() }) }));
vi.mock('@/components/ui/task/entities/TaskCreator', () => ({
	default: () => null
}));

it('applies task exclusions only on recalculation and restores the full estimate', () => {
	const project = {
		id: 1,
		name: 'Оценка',
		budget: null,
		budget_hours: null,
		deadline: null,
		progress: 0,
		preliminary_estimate: '300.30',
		tasks: [
			{
				id: 1,
				title: 'Дизайн',
				status: 'OPEN',
				preliminary_estimate: '100.10'
			},
			{
				id: 2,
				title: 'Разработка',
				status: 'OPEN',
				preliminary_estimate: '200.20'
			},
			{ id: 3, title: 'Без ставки', status: 'OPEN', preliminary_estimate: '0' }
		]
	};
	render(<ProjectTasksView project={project} canCreate tagsOptions={[]} />);
	const recalculate = screen.getByRole('button', {
		name: 'Пересчитать стоимость'
	});
	const design = screen.getByRole('checkbox', {
		name: 'Исключить из оценки: Дизайн'
	});
	fireEvent.click(design);
	expect(screen.getByText('300,3 ₽')).toBeVisible();
	fireEvent.click(recalculate);
	expect(screen.getByText('200,2 ₽')).toBeVisible();
	fireEvent.click(
		screen.getByRole('checkbox', { name: 'Исключить из оценки: Разработка' })
	);
	fireEvent.click(
		screen.getByRole('checkbox', { name: 'Исключить из оценки: Без ставки' })
	);
	fireEvent.click(recalculate);
	expect(screen.getByText('0 ₽')).toBeVisible();
	for (const checkbox of screen.getAllByRole('checkbox')) {
		fireEvent.click(checkbox);
	}
	fireEvent.click(recalculate);
	expect(screen.getByText('300,3 ₽')).toBeVisible();
	for (const task of project.tasks) {
		expect(screen.getByRole('link', { name: task.title })).toBeVisible();
	}
});
