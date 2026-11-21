import getTaskExport from '@/api/requests/task/export_tasks/client/req';

export type TaskExportFormat = 'csv' | 'excel';

/** Downloads a backend-generated export for the filtered page; propagates request failures. */
export async function downloadTaskExport(
	search: string,
	format: TaskExportFormat
): Promise<void> {
	const blob = await getTaskExport(new URLSearchParams(search), format);
	const url = URL.createObjectURL(blob);
	const link = document.createElement('a');
	link.href = url;
	link.download = `tasks.${format === 'csv' ? 'csv' : 'xlsx'}`;
	document.body.appendChild(link);
	link.click();
	link.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}
