import { App } from 'antd';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';
import { Task } from '@/entities/task.interface';
import TaskExport from '@/components/ui/task/features/TaskExport';
import getTaskExport from '@/api/requests/task/export_tasks/client/req';
import { downloadTaskExport } from '@/utils/taskExport';

vi.mock('@/utils/isMockEnabled', () => ({ default: () => false }));
afterEach(() => vi.unstubAllGlobals());

it('requests the backend file with translated filters, sorting, pagination and credentials', async () => {
	const blob = new Blob(['server file']);
	const fetch = vi.fn().mockResolvedValue({ ok: true, blob: async () => blob });
	vi.stubGlobal('fetch', fetch);
	const result = await getTaskExport(
		new URLSearchParams(
			'q=release&user=4&tag=2&sortBy=priority&sortOrder=asc&offset=20&limit=10&view=list&reportProject=Demo&reportType=urgentTasks'
		),
		'excel'
	);
	expect(result).toBe(blob);
	const [url, options] = fetch.mock.calls[0];
	const params = new URL(url, 'http://localhost').searchParams;
	expect(url).toContain('/api/backend/task/export?');
	expect(params.get('user_ids')).toBe('4');
	expect(params.get('tag_ids')).toBe('2');
	expect(params.get('sort_by')).toBe('priority');
	expect(params.get('sort_order')).toBe('asc');
	expect(params.get('q')).toBe('release');
	expect(params.get('offset')).toBe('20');
	expect(params.get('limit')).toBe('10');
	expect(params.get('format')).toBe('excel');
	expect(params.has('view')).toBe(false);
	expect(params.has('reportProject')).toBe(false);
	expect(params.has('reportType')).toBe(false);
	expect(options.credentials).toBe('include');
});

it('disables empty exports and displays backend errors without downloading', async () => {
	const fetch = vi
		.fn()
		.mockResolvedValue(
			new Response(JSON.stringify({ detail: 'Task access denied' }), {
				status: 403
			})
		);
	vi.stubGlobal('fetch', fetch);
	const { rerender } = render(
		<App>
			<TaskExport tasks={[]} search="" />
		</App>
	);
	expect(screen.getByRole('button', { name: 'Экспорт CSV' })).toBeDisabled();
	expect(screen.getByRole('button', { name: 'Экспорт Excel' })).toBeDisabled();
	rerender(
		<App>
			<TaskExport tasks={[{ id: 1 } as Task]} search="q=release" />
		</App>
	);
	await userEvent.click(screen.getByRole('button', { name: 'Экспорт CSV' }));
	expect(await screen.findByText('Task access denied')).toBeVisible();
	await waitFor(() =>
		expect(screen.getByRole('button', { name: 'Экспорт CSV' })).toBeEnabled()
	);
});

it('reports network failures', async () => {
	vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')));
	await expect(getTaskExport(new URLSearchParams(), 'csv')).rejects.toThrow(
		'Ошибка сети'
	);
});

it.each(['csv', 'excel'] as const)(
	'downloads the backend %s blob with the correct extension',
	async (format) => {
		const blob = new Blob(['backend bytes']);
		vi.stubGlobal(
			'fetch',
			vi.fn().mockResolvedValue({ ok: true, blob: async () => blob })
		);
		const createObjectURL = vi.fn().mockReturnValue('blob:export');
		const revokeObjectURL = vi.fn();
		Object.defineProperty(URL, 'createObjectURL', {
			configurable: true,
			value: createObjectURL
		});
		Object.defineProperty(URL, 'revokeObjectURL', {
			configurable: true,
			value: revokeObjectURL
		});
		const click = vi
			.spyOn(HTMLAnchorElement.prototype, 'click')
			.mockImplementation(function (this: HTMLAnchorElement) {
				expect(this.download).toBe(
					`20261201_Tasks_Проект_urgentTasks.${format === 'csv' ? 'csv' : 'xlsx'}`
				);
				expect(this.href).toBe('blob:export');
			});
		vi.useFakeTimers();
		vi.setSystemTime(new Date(2026, 11, 1, 12));
		try {
			await downloadTaskExport(
				'ids=1&reportProject=Проект&reportType=urgentTasks',
				format
			);
			expect(createObjectURL).toHaveBeenCalledWith(blob);
			expect(click).toHaveBeenCalledOnce();
			expect(document.querySelector('a[download]')).toBeNull();
			vi.runAllTimers();
			expect(revokeObjectURL).toHaveBeenCalledWith('blob:export');
		} finally {
			vi.useRealTimers();
			click.mockRestore();
		}
	}
);
