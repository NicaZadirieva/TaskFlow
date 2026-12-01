import getTaskExport from '@/api/requests/task/export_tasks/client/req';

export type TaskExportFormat = 'csv' | 'excel';

function sanitizeProjectName(name: string): string {
	return (
		Array.from(name.trim(), (character) =>
			character.charCodeAt(0) < 32 || '<>:"/\\|?*'.includes(character)
				? '_'
				: character
		).join('') || 'allProjects'
	);
}

/** Downloads a backend-generated export for the filtered page; propagates request failures. */
export async function downloadTaskExport(
	search: string,
	format: TaskExportFormat
): Promise<void> {
	const params = new URLSearchParams(search);
	const now = new Date();
	const date = [
		now.getFullYear(),
		String(now.getMonth() + 1).padStart(2, '0'),
		String(now.getDate()).padStart(2, '0')
	].join('');
	const project = sanitizeProjectName(
		params.get('reportProject') ?? 'allProjects'
	);
	const requestedType = params.get('reportType');
	const reportType = ['urgentTasks', 'overdueTasks', 'overtimeTasks'].includes(
		requestedType ?? ''
	)
		? requestedType
		: params.size > 0
			? 'filteredTasks'
			: 'allTasks';
	const blob = await getTaskExport(params, format);
	const url = URL.createObjectURL(blob);
	const link = document.createElement('a');
	link.href = url;
	link.download = `${date}_Tasks_${project}_${reportType}.${format === 'csv' ? 'csv' : 'xlsx'}`;
	document.body.appendChild(link);
	link.click();
	link.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}
