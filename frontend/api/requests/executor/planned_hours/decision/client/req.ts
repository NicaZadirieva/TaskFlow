import isMockEnabled from '@/utils/isMockEnabled';
import type { DecideHours } from '../../types';
import decisionMock from '../req.mock';
import { decisionReal } from './req.real';

/** Saves the owner's decision using the configured API source. */
export default async function decideHoursReq(id: number, data: DecideHours) {
	return isMockEnabled() ? decisionMock() : decisionReal(id, data);
}
