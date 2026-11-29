import type { HoursNotification } from '../types';

/** Mock mode has no persisted estimate reviews. */
export default async function getNotificationsMock(): Promise<HoursNotification[]> {
	return [];
}
