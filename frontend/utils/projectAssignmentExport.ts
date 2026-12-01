import getAssignmentHistoryExport from '@/api/requests/project/export_assignment_history/client/req';
import type { TaskExportFormat } from './taskExport';

/** Downloads all accessible assignment events in the project; propagates request errors. */
export async function downloadProjectAssignmentExport(projectId: number, format: TaskExportFormat): Promise<void> {
	const blob = await getAssignmentHistoryExport(projectId, format);
	const url = URL.createObjectURL(blob);
	const link = document.createElement('a');
	link.href = url;
	link.download = `project_${projectId}_assignments.${format === 'csv' ? 'csv' : 'xlsx'}`;
	document.body.appendChild(link);
	link.click();
	link.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}
