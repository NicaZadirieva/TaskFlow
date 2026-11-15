import isMockEnabled from '@/utils/isMockEnabled';
import getProjectMock from '../req.mock';
import { getProjectServerReal } from './req.real';

export default async function getProjectServerReq(id: string) {
	return isMockEnabled() ? getProjectMock(id) : getProjectServerReal(id);
}

export function currentTime() {
	return Date.now();
}
