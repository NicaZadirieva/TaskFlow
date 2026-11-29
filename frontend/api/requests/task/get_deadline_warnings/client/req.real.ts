import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { TaskDeadlineWarning } from '../types';

/** Loads all accessible deadline conflicts; rejects on network or API errors. */
export async function getDeadlineWarningsReal(): Promise<TaskDeadlineWarning[]> {
	const response = await fetch(`${getBackendUrl()}/task/deadline-warnings`, {
		credentials: 'include',
		cache: 'no-store',
		headers: { Accept: 'application/json' }
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
	return response.json();
}
