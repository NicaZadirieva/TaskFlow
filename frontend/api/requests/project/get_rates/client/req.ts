import isMockEnabled from '@/utils/isMockEnabled';
import { getProjectRates as realRequest } from './req.real';
import { getProjectRates as mockRequest } from '../req.mock';

/** Returns project rates from the configured source, propagating request failures. */
export async function getProjectRates(projectId: number) {
	return isMockEnabled() ? mockRequest() : realRequest(projectId);
}
