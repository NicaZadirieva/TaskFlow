import isMockEnabled from '@/utils/isMockEnabled';
import getProjectMock from '../req.mock';
import { getProjectClientReal } from './req.real';

/** Returns one project or throws when it is unavailable to the current user. */
export default async function getProjectClientReq(id: string) {
	return isMockEnabled() ? getProjectMock(id) : getProjectClientReal(id);
}
