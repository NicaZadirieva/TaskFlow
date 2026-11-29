import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { DecideHours } from '../../types';

/** Persists an owner decision; the server applies accepted estimates atomically. */
export async function decisionReal(id: number, data: DecideHours): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/executor/planned-hours/${id}/decision`, {
		method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
