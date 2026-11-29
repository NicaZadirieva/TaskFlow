import isMockEnabled from '@/utils/isMockEnabled';
import getNotificationsMock from '../req.mock';
import { getNotificationsReal } from './req.real';

/** Loads estimate notifications from the configured source. */
export default async function getHoursNotificationsReq() {
	return isMockEnabled() ? getNotificationsMock() : getNotificationsReal();
}
