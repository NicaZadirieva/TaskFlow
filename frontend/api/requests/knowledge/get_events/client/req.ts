import getBackendUrl from '@/utils/getBackendUrl';
import type { KnowledgeEvent } from '@/api/types/knowledge.types';

/** Load the authenticated recipient's unread knowledge events. */
export default async function getKnowledgeEvents(): Promise<KnowledgeEvent[]> {
	const response = await fetch(`${getBackendUrl()}/knowledge/events`, { credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось загрузить события знаний') }
	return await response.json();
}
