import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import FitEstimate from '@/components/ui/task/features/FitEstimate';
import fitEstimate from '@/api/requests/task/fit_estimate/client/req';
import updateTask from '@/api/requests/task/update_task/client/req';
import isMockEnabled from '@/utils/isMockEnabled';
import type { FitEstimateResponse } from '@/api/requests/task/fit_estimate/types';
import type { Executor } from '@/entities/executor.interface';
import { fromTaskOut } from '@/api/dto/task/get_tasks/mapper/fromTaskOut';
import useQualificationEnabled from '@/hooks/useQualificationEnabled';

vi.mock('@/api/requests/task/fit_estimate/client/req');
vi.mock('@/utils/isMockEnabled');
vi.mock('@/hooks/useQualificationEnabled');

const existing: Executor = {
	id: 10,
	userId: 4,
	login: 'fixed',
	email: 'fixed@example.test',
	userName: 'Уже назначен',
	roleInTask: 'Backend',
	planned: 3,
	hours: 2,
	hourlyRate: 100,
	isActive: true
};

const result: FitEstimateResponse = {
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
	planned_hours: '8',
	planned_budget: '1300',
	hours_delta: '0',
	budget_delta: '0',
	exact: true
};

beforeEach(() => {
	vi.mocked(useQualificationEnabled).mockReturnValue(false);
	vi.mocked(fitEstimate).mockResolvedValue(result);
});

it('hides qualification and preserves legacy requests when disabled', async () => {
	render(<FitEstimate hours={8} budget={1300} assignees={[]} onApply={vi.fn()} />);
	expect(screen.queryByRole('switch', { name: 'Учитывать квалификацию' })).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Подобрать исполнителей под план' }));
	await screen.findByRole('button', { name: 'Применить подбор' });
	expect(vi.mocked(fitEstimate).mock.lastCall?.[0]).not.toHaveProperty('qualification');
});

it('sends qualification policy, explains risk and invalidates a preview on policy changes', async () => {
	vi.mocked(useQualificationEnabled).mockReturnValue(true);
	vi.mocked(fitEstimate).mockResolvedValue({ ...result, additions: [{
		...result.additions[0], qualification: { level: 3, score: '0.75', risk: 'high' }
	}] });
	render(<FitEstimate hours={8} budget={1300} assignees={[]} onApply={vi.fn()} />);
	fireEvent.click(screen.getByRole('switch', { name: 'Учитывать квалификацию' }));
	fireEvent.mouseDown(screen.getByLabelText('Минимальный уровень (допуск)'));
	fireEvent.click(await screen.findByText('Уровень 2'));
	fireEvent.mouseDown(screen.getByLabelText('Желательный уровень'));
	fireEvent.click((await screen.findAllByText('Уровень 4')).at(-1)!);
	fireEvent.click(screen.getByRole('button', { name: 'Подобрать исполнителей под план' }));
	await screen.findByRole('button', { name: 'Применить подбор' });
	expect(fitEstimate).toHaveBeenLastCalledWith(expect.objectContaining({
		qualification: { minimum_level: 2, preferred_level: 4 },
		estimated_hours: '8', estimated_budget: '1300'
	}));
	expect(screen.getByText('Высокий риск')).toBeVisible();
	expect(screen.getByText('Квалификация: 3; оценка соответствия: 75%', { exact: false })).toBeVisible();
	fireEvent.click(screen.getByRole('switch', { name: 'Учитывать квалификацию' }));
	expect(screen.queryByRole('button', { name: 'Применить подбор' })).not.toBeInTheDocument();
	fireEvent.click(screen.getByRole('button', { name: 'Подобрать исполнителей под план' }));
	await screen.findByRole('button', { name: 'Применить подбор' });
	expect(vi.mocked(fitEstimate).mock.lastCall?.[0]).not.toHaveProperty('qualification');
});

it('previews and appends new assignees without replacing saved hours', async () => {
	const apply = vi.fn();
	render(
		<FitEstimate
			taskId={1}
			version={3}
			projectId={2}
			hours={8}
			budget={1300}
			assignees={[existing]}
			onApply={apply}
		/>
	);
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	expect(await screen.findByText('План совпадает с оценкой')).toBeVisible();
	expect(apply).not.toHaveBeenCalled();
	expect(fitEstimate).toHaveBeenCalledWith(
		expect.objectContaining({ task_id: 1, version: 3, draft_executors: [] })
	);
	fireEvent.click(screen.getByRole('button', { name: 'Применить подбор' }));
	expect(apply).toHaveBeenCalledWith([
		expect.objectContaining({ userId: 5, planned: 5, hours: 0 })
	]);
	expect(existing).toMatchObject({ hours: 2, planned: 3, hourlyRate: 100 });
});

it('includes all unsaved candidates as fixed estimates during creation', async () => {
	render(
		<FitEstimate
			projectId={2}
			hours={8}
			budget={1300}
			assignees={[{ ...existing, id: undefined }]}
			onApply={vi.fn()}
		/>
	);
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	await screen.findByRole('button', { name: 'Применить подбор' });
	expect(fitEstimate).toHaveBeenCalledWith(
		expect.objectContaining({
			draft_executors: [{ user_id: 4, role_in_task: 'Backend', planned: '3' }]
		})
	);
});

it('discards a preview after the target or assignment list changes', async () => {
	const props = {
		hours: 8,
		budget: 1300,
		assignees: [existing],
		onApply: vi.fn()
	};
	const view = render(<FitEstimate {...props} />);
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	await screen.findByRole('button', { name: 'Применить подбор' });
	view.rerender(<FitEstimate {...props} budget={1400} />);
	expect(
		screen.queryByRole('button', { name: 'Применить подбор' })
	).not.toBeInTheDocument();
});

it('shows failures and allows another calculation', async () => {
	vi.mocked(fitEstimate).mockRejectedValueOnce(new Error('network'));
	render(
		<FitEstimate hours={8} budget={1300} assignees={[]} onApply={vi.fn()} />
	);
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	expect(
		await screen.findByText(
			'Не удалось подобрать исполнителей. Проверьте ставки и повторите попытку'
		)
	).toBeVisible();
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	expect(await screen.findByText('План совпадает с оценкой')).toBeVisible();
});

it('explains an unreachable target without claiming a match', async () => {
	vi.mocked(fitEstimate).mockResolvedValue({
		...result,
		exact: false,
		budget_delta: '100'
	});
	render(
		<FitEstimate hours={8} budget={1200} assignees={[]} onApply={vi.fn()} />
	);
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	expect(await screen.findByText('Точное совпадение не найдено')).toBeVisible();
	expect(screen.getByText(/Отклонение: 0 ч, 100 ₽/)).toBeVisible();
});

it('sends only unsaved assignments to the update API', async () => {
	vi.mocked(isMockEnabled).mockReturnValue(false);
	const fetchMock = vi
		.fn()
		.mockResolvedValue({ ok: true, json: async () => ({ version: 4 }) });
	vi.stubGlobal('fetch', fetchMock);
	try {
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
			executors: [],
			overdue_days: 0
		});
		task.assignees = [
			existing,
			{ ...existing, id: undefined, userId: 5, hours: 0, planned: 5 }
		];
		expect(await updateTask(task, 3)).toBe(4);
		await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce());
		const body = JSON.parse(fetchMock.mock.calls[0][1].body);
		expect(body.new_executors).toHaveLength(1);
		expect(body.new_executors[0]).toMatchObject({
			user_id: 5,
			planned: 5,
			hours: 0
		});
	} finally {
		vi.unstubAllGlobals();
	}
});

it('sends multiple role counts and invalidates the preview when requirements change', async () => {
	render(
		<FitEstimate hours={8} budget={1300} assignees={[]} onApply={vi.fn()} />
	);
	fireEvent.click(screen.getByRole('button', { name: 'Добавить роль' }));
	fireEvent.change(screen.getByLabelText('Роль 1'), {
		target: { value: 'Backend' }
	});
	fireEvent.change(screen.getByLabelText('Количество 1'), {
		target: { value: '3' }
	});
	fireEvent.click(screen.getByRole('button', { name: 'Добавить роль' }));
	fireEvent.change(screen.getByLabelText('Роль 2'), {
		target: { value: 'Frontend' }
	});
	fireEvent.click(
		screen.getByRole('button', { name: 'Подобрать исполнителей под план' })
	);
	await screen.findByRole('button', { name: 'Применить подбор' });
	expect(fitEstimate).toHaveBeenLastCalledWith(
		expect.objectContaining({
			role_requirements: [
				{ role: 'Backend', count: 3 },
				{ role: 'Frontend', count: 1 }
			]
		})
	);
	fireEvent.click(screen.getByRole('button', { name: 'Удалить роль 1' }));
	expect(
		screen.queryByRole('button', { name: 'Применить подбор' })
	).not.toBeInTheDocument();
});
