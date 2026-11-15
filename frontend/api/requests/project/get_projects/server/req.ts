import isMockEnabled from '@/utils/isMockEnabled';
import getProjectMock from '../req.mock';
import { getProjectsServerReal } from './req.real';

export default async function getProjectsServerReq() {
	return isMockEnabled() ? getProjectMock() : getProjectsServerReal();
}
