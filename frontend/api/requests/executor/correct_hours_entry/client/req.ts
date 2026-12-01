import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';
import mockRequest from '../req.mock';

/** Save an hours entry change; reject failed or unavailable requests. */
export default async function correctHoursEntry(
	taskId: number,
	eventId: number,
	hours: number,
	localStartedAt: string
): Promise<void> {
	if (isMockEnabled()) {
		await mockRequest();
		return;
	}
	const response = await fetch(
		`${getBackendUrl()}/executor/hours/${eventId}/correction`,
		{
			method: 'PUT',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({
				task_id: taskId,
				hours,
				local_started_at: localStartedAt
			})
		}
	);
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
}
