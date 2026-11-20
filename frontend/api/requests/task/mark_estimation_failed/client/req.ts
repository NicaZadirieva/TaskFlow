import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';

/** Persist the incorrect-estimate event; reject unsuccessful requests. */
export default async function markEstimationFailed(taskId: number): Promise<void> {
	if (isMockEnabled()) {
		return;
	}
	const response = await fetch(`${getBackendUrl()}/task/${taskId}/estimation-failed`, {
		method: 'POST',
		credentials: 'include'
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
