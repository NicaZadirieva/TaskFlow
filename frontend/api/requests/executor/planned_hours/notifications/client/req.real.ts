import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { HoursNotification } from '../../types';

/** Returns accessible estimate notifications; rejects API and network failures. */
export async function getNotificationsReal(): Promise<HoursNotification[]> {
	const response = await fetch(`${getBackendUrl()}/executor/planned-hours/notifications`, {
		credentials: 'include', cache: 'no-store'
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
	return response.json();
}
