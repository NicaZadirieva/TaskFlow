import getBackendUrl from '@/utils/getBackendUrl';

export interface KnowledgeTaskOption { id: number; title: string; linked: boolean }

/** Load only the current executor's active tasks in this knowledge's project. */
export default async function getOwnKnowledgeTasks(projectId: number, knowledgeId: number): Promise<KnowledgeTaskOption[]> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}/tasks`, { credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось загрузить ваши задачи') }
	return await response.json();
}
