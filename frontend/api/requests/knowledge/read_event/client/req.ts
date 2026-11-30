import getBackendUrl from '@/utils/getBackendUrl';

/** Acknowledge a personal knowledge event, rejecting failed writes. */
export default async function readKnowledgeEvent(eventId: number): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/knowledge/events/${eventId}/read`, { method: 'POST', credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось отметить уведомление прочитанным') }
}
