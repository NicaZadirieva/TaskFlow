import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { ProposeHours } from '../../types';

/** Persists an estimate proposal, rejecting failed or stale submissions. */
export async function disputeReal(id: number, data: ProposeHours): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/executor/planned-hours/${id}/dispute`, {
		method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data)
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
