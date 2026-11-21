import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { TaskStatistics } from '../types';

/** Loads statistics for accessible tasks; rejects on an API or network error. */
export async function getTaskStatisticsReal(projectId: number): Promise<TaskStatistics> {
	const response = await fetch(`${getBackendUrl()}/task/statistics?project_id=${projectId}`, {
		credentials: 'include',
		cache: 'no-store',
		headers: { Accept: 'application/json' }
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
	return response.json();
}
