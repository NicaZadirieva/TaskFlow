import getBackendUrl from '@/utils/getBackendUrl';

/** Permanently delete a knowledge entry in an accessible project. */
export default async function deleteKnowledge(projectId: number, knowledgeId: number): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}`, { method: 'DELETE', credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось удалить материал') }
}
