import isMockEnabled from '@/utils/isMockEnabled';
import getTaskStatisticsMock from '../req.mock';
import { getTaskStatisticsReal } from './req.real';

/** Selects the configured statistics source and propagates request errors. */
export default async function getTaskStatisticsReq(projectId: number) {
	if (isMockEnabled()) {
		return getTaskStatisticsMock();
	}
	return getTaskStatisticsReal(projectId);
}
