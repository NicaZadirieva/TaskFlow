import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';

/** Save a task comment; reject unavailable or failed requests. */
export default async function addTaskComment(taskId: number, text: string): Promise<void> {
	if (isMockEnabled()) {
		throw new Error('Комментарии недоступны в демонстрационном режиме');
	}
	const response = await fetch(`${getBackendUrl()}/task/${taskId}/comments`, {
		method: 'POST',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ text })
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
