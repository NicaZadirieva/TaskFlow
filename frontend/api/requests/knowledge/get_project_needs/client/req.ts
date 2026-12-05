import getBackendUrl from '@/utils/getBackendUrl';

export interface ProjectKnowledgeNeed {
	user_id: number;
	task_id: number;
	task_title: string;
	knowledge_id: number;
	knowledge_title: string;
	status: 'open' | 'satisfied';
}

/** Load the current user's needs in a project, or visible executor needs for owners. */
export default async function getProjectKnowledgeNeeds(projectId: number): Promise<ProjectKnowledgeNeed[]> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/needs`, { credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось загрузить потребности задач') }
	return await response.json();
}
