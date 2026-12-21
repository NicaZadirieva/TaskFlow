import getBackendUrl from '@/utils/getBackendUrl';
import type { Notification } from '@/entities/notification.interface';

export default async function getNotifications(): Promise<Notification[]> {
	const response = await fetch(`${getBackendUrl()}/notifications`, {
		credentials: 'include'
	});
	if (!response.ok) {
		throw new Error('Не удалось загрузить уведомления');
	}
	return await response.json();
}
