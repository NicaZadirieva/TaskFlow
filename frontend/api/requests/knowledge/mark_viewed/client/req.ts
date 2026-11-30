import getBackendUrl from '@/utils/getBackendUrl';

/** Mark a knowledge as viewed for the authenticated user; reject failed saves. */
export default async function markKnowledgeViewed(projectId: number, knowledgeId: number): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}/view`, { method: 'POST', credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось сохранить отметку просмотра') }
}
