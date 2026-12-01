import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import isMockEnabled from '@/utils/isMockEnabled';
import getExportMock from '../req.mock';
import type { TaskExportFormat } from '@/utils/taskExport';

/** Returns the full project assignment report; throws on API or network failures. */
export default async function getAssignmentHistoryExport(projectId: number, format: TaskExportFormat): Promise<Blob> {
	if (isMockEnabled()) {
		return getExportMock();
	}
	let response: Response;
	try {
		response = await fetch(`${getBackendUrl()}/project/${projectId}/assignment-history/export?format=${format}`, { credentials: 'include' });
	} catch {
		throw new RequestError('Ошибка сети', 'NETWORK');
	}
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, `HTTP ${response.status}`), response.status);
	}
	return response.blob();
}
