import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import EditTaskForm from '@/components/ui/task/features/EditTaskForm';
import RequestError from '@/api/utils/error';

it('keeps edited values and retries with the latest validated form data', async () => {
	const save = vi
		.fn()
		.mockRejectedValueOnce(new TypeError('Failed to fetch'))
		.mockResolvedValue(undefined);
	render(<EditTaskForm saveTask={save} updateTask={vi.fn()} />);
	const title = screen.getByPlaceholderText('Например: Подготовить отчёт');
	fireEvent.change(title, { target: { value: 'Первая версия' } });
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	expect(
		await screen.findByText('Не удалось сохранить задачу — попробуйте позже')
	).toBeVisible();
	expect(title).toHaveValue('Первая версия');
	expect(screen.queryByText('Failed to fetch')).not.toBeInTheDocument();
	fireEvent.change(title, { target: { value: 'Исправленная версия' } });
	fireEvent.click(screen.getByRole('button', { name: 'Повторить' }));
	await waitFor(() => expect(save).toHaveBeenCalledTimes(2));
	expect(save.mock.calls[1][0].title).toBe('Исправленная версия');
	await waitFor(() =>
		expect(screen.queryByRole('alert')).not.toBeInTheDocument()
	);
}, 15000);

it('explains version conflicts without exposing server details', async () => {
	const save = vi
		.fn()
		.mockRejectedValue(new RequestError('internal conflict detail', 409));
	render(<EditTaskForm saveTask={save} updateTask={vi.fn()} />);
	fireEvent.change(screen.getByPlaceholderText('Например: Подготовить отчёт'), {
		target: { value: 'Задача' }
	});
	fireEvent.click(screen.getByRole('button', { name: 'Сохранить' }));
	expect(
		await screen.findByText(
			'Задача была изменена — обновите страницу перед сохранением'
		)
	).toBeVisible();
	expect(
		screen.queryByText('internal conflict detail')
	).not.toBeInTheDocument();
}, 15000);
