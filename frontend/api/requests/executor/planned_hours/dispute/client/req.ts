import isMockEnabled from '@/utils/isMockEnabled';
import type { ProposeHours } from '../../types';
import disputeMock from '../req.mock';
import { disputeReal } from './req.real';

/** Submits the assignee's estimate, propagating stale review errors. */
export default async function disputeHoursReq(id: number, data: ProposeHours) {
	return isMockEnabled() ? disputeMock() : disputeReal(id, data);
}
