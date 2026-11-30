import getBackendUrl from '@/utils/getBackendUrl';

/** Update knowledge as its author or owner and propagate save errors. */
export default async function updateKnowledge(projectId: number, knowledgeId: number, input: { title: string; description: string }): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}`, { method: 'PUT', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) });
	if (!response.ok) { throw new Error('Не удалось сохранить знание') }
}
