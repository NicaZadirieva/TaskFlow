import isMockEnabled from '@/utils/isMockEnabled';
import getTaskStatisticsMock from '../req.mock';
import { getTaskStatisticsReal } from './req.real';

/** Selects the configured statistics source and propagates request errors. */
export default async function getTaskStatisticsReq() {
	if (isMockEnabled()) {
		return getTaskStatisticsMock();
	}
	return getTaskStatisticsReal();
}
