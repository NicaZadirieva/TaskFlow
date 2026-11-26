import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import getFitEstimateOptionsMock from '../mock';
import type { FitEstimateOptions } from '../types';

/** Read server capabilities; reject failed requests so callers can hide unavailable UI. */
export default async function getFitEstimateOptions(signal?: AbortSignal): Promise<FitEstimateOptions> {
	if (isMockEnabled()) {
		return getFitEstimateOptionsMock();
	}
	const response = await fetch(`${getBackendUrl()}/task/fit-estimate/options`, {
		credentials: 'include',
		cache: 'no-store',
		signal
	});
	if (!response.ok) {
		throw new Error('Не удалось получить настройки подбора');
	}
	return response.json();
}
