import isMockEnabled from '@/utils/isMockEnabled';
import addHoursMock from '../req.mock';
import { AddHoursRequest } from '../types';
import addHoursReal from './req.real';

/** Add time to an assignment; reject failed requests. */
export default async function addHours(dto: AddHoursRequest): Promise<void> {
	if (isMockEnabled()) {
		return addHoursMock(dto);
	}
	return addHoursReal(dto);
}
