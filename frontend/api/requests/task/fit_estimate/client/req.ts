import RequestError from '@/api/utils/error';
import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { FitEstimateRequest, FitEstimateResponse } from '../types';

/** Preview additional assignees; reject unavailable or unsuccessful requests. */
export default async function fitEstimate(data: FitEstimateRequest): Promise<FitEstimateResponse> {
	if (isMockEnabled()) {
		throw new Error('Автоподбор недоступен в демонстрационном режиме');
	}
	const response = await fetch(`${getBackendUrl()}/task/fit-estimate`, {
		method: 'POST',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(data)
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
	return response.json();
}
