import RequestError from '@/api/utils/error';
import type { Status } from '@/entities/task.interface';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';

/** Save a task's status; reject mock mode and unsuccessful responses. */
export default async function updateTaskStatus(
	taskId: number,
	version: number,
	status: Status
): Promise<number> {
	if (isMockEnabled()) {
		throw new Error('Смена статуса недоступна в демонстрационном режиме');
	}
	const response = await fetch(`${getBackendUrl()}/task/${taskId}/status`, {
		method: 'PATCH',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ version, status })
	});
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
	return ((await response.json()) as { version: number }).version;
}
