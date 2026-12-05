import getBackendUrl from '@/utils/getBackendUrl';

/** Update the current user's task knowledge need status. */
export default async function updateProjectKnowledgeNeed(projectId: number, taskId: number, knowledgeId: number, status: 'open' | 'satisfied', userId?: number): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/needs/${taskId}/${knowledgeId}`, { method: 'PATCH', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status, user_id: userId }) });
	if (!response.ok) { throw new Error('Не удалось обновить потребность в знаниях') }
}
