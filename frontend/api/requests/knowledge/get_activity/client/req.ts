import getBackendUrl from '@/utils/getBackendUrl';
import type { KnowledgeActivity } from '@/api/types/knowledge.types';
import getKnowledgeEvents from '../../get_events/client/req';

/** Load the recent activity timeline for one project the current user can access. */
export default async function getKnowledgeActivity(projectId: number): Promise<KnowledgeActivity[]> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/activity`, { credentials: 'include' });
	if (response.status === 405) {
		const notifications = await getKnowledgeEvents();
		return notifications
			.filter((event) => event.project_id === projectId)
			.map((event) => ({
				id: event.id,
				project_id: event.project_id,
				knowledge_id: event.knowledge_id,
				knowledge_title: event.knowledge_title,
				kind: event.kind,
				actor_name: event.actor_name,
				entity_title: null,
				question_id: event.question_id,
				task_id: null,
				created_at: event.created_at
			}));
	}
	if (!response.ok) { throw new Error(`Не удалось загрузить историю знаний (HTTP ${response.status})`) }
	return await response.json();
}
