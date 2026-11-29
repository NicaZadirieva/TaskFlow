import isMockEnabled from '@/utils/isMockEnabled';
import getDeadlineWarningsMock from '../req.mock';
import { getDeadlineWarningsReal } from './req.real';

/** Selects the configured notification source and propagates errors. */
export default async function getDeadlineWarningsReq() {
	return isMockEnabled() ? getDeadlineWarningsMock() : getDeadlineWarningsReal();
}
