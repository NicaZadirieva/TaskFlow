import getBackendUrl from '@/utils/getBackendUrl';

/** Archive or restore an entry in an accessible project. */
export default async function setKnowledgeArchived(projectId: number, knowledgeId: number, archived: boolean): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}/archive?archived=${archived}`, { method: 'PATCH', credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось изменить статус материала') }
}
