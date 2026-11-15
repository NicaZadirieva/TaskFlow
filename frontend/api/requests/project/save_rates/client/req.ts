import isMockEnabled from '@/utils/isMockEnabled';
import { saveProjectRates as realRequest } from './req.real';
import { saveProjectRates as mockRequest } from '../req.mock';
import type { ProjectRate } from '@/api/types/project-rate.types';

/** Replaces project rates using the configured source, propagating request failures. */
export async function saveProjectRates(
	projectId: number,
	rates: ProjectRate[]
) {
	return isMockEnabled()
		? mockRequest()
		: realRequest(projectId, rates);
}
