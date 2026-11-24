import {
	act,
	render,
	renderHook,
	screen,
	waitFor
} from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { onlineManager, useQuery } from '@tanstack/react-query';
import { Providers } from '@/app/providers';

function connectivity(online: boolean) {
	Object.defineProperty(navigator, 'onLine', {
		configurable: true,
		value: online
	});
	window.dispatchEvent(new Event(online ? 'online' : 'offline'));
}

afterEach(() => {
	act(() => connectivity(true));
	onlineManager.setOnline(true);
});

it('shows the offline status immediately and removes it on reconnect', async () => {
	connectivity(false);
	render(
		<Providers>
			<span>Задачи</span>
		</Providers>
	);
	expect(screen.getByRole('status')).toHaveTextContent('Нет сети');
	act(() => connectivity(true));
	expect(screen.queryByRole('status')).not.toBeInTheDocument();
});

it.each(['tasks', 'task-activity'])(
	'keeps %s cached offline and synchronizes on reconnect',
	async (key) => {
		const load = vi.fn().mockResolvedValue(['Сохранено']);
		const { result } = renderHook(
			() =>
				useQuery({
					queryKey: [key],
					queryFn: load,
					gcTime: Infinity
				}),
			{ wrapper: Providers }
		);
		await waitFor(() => expect(result.current.data).toEqual(['Сохранено']));
		act(() => connectivity(false));
		load.mockResolvedValue(['Обновлено']);
		await act(async () => {
			void result.current.refetch();
		});
		expect(load).toHaveBeenCalledTimes(1);
		expect(result.current.data).toEqual(['Сохранено']);
		act(() => connectivity(true));
		await waitFor(() => expect(result.current.data).toEqual(['Обновлено']));
	}
);
