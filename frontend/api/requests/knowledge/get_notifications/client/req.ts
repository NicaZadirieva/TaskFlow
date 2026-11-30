import getBackendUrl from '@/utils/getBackendUrl';
import type { KnowledgeNotification } from '@/api/types/knowledge.types';

/** Load owner knowledge requests; the server returns no requests for other roles. */
export default async function getKnowledgeNotifications(): Promise<KnowledgeNotification[]> {
	const response = await fetch(`${getBackendUrl()}/knowledge/notifications`, { credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось загрузить запросы знаний') }
	return await response.json();
}
