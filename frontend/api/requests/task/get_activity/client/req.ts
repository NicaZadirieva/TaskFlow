import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { TaskActivity } from '@/api/types/task-activity.types';

/** Load persisted task activity; reject failed requests. */
export default async function getTaskActivity(taskId: number): Promise<TaskActivity[]> {
	if (isMockEnabled()) {
		return [];
	}
	const response = await fetch(`${getBackendUrl()}/task/${taskId}/activity`, {
		method: 'GET',
		credentials: 'include',
		cache: 'no-store'
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
	return response.json();
}
