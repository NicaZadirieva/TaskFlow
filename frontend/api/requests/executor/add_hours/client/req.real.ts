import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import { AddHoursRequest } from '../types';

/** Persist additional assignment hours; reject unsuccessful responses. */
export default async function addHoursReal(dto: AddHoursRequest): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/executor/hours/add`, {
		method: 'PUT',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(dto)
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
