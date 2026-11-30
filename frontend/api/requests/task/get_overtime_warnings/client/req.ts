import isMockEnabled from '@/utils/isMockEnabled';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import RequestError from '@/api/utils/error';
import getOvertimeWarningsMock from '../req.mock';
import type { ProjectOvertimeWarning } from '../types';

/** Loads current project overtime totals, preserving server-side task access checks. */
export default async function getOvertimeWarnings(): Promise<
	ProjectOvertimeWarning[]
> {
	if (isMockEnabled()) {
		return getOvertimeWarningsMock();
	}
	const response = await fetch(`${getBackendUrl()}/task/overtime-warnings`, {
		credentials: 'include',
		cache: 'no-store',
		headers: { Accept: 'application/json' }
	});
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
	return response.json();
}
