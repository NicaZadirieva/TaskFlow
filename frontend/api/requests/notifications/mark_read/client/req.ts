import getBackendUrl from '@/utils/getBackendUrl';

export default async function markNotificationRead(notificationId: number): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/notifications/${notificationId}/read`, {
		method: 'POST',
		credentials: 'include'
	});
	if (!response.ok) {
		throw new Error('Не удалось отметить уведомление прочитанным');
	}
}
