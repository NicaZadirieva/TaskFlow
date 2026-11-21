import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';
import mockRequest from '../req.mock';

/** Save an hours entry change; reject failed or unavailable requests. */
export default async function permitHoursEdit(
	taskId: number,
	eventId: number
): Promise<void> {
	if (isMockEnabled()) {
		await mockRequest();
		return;
	}
	const response = await fetch(
		`${getBackendUrl()}/executor/hours/${eventId}/permission`,
		{
			method: 'PUT',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({ task_id: taskId })
		}
	);
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
}
