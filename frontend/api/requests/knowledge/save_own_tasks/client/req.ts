import getBackendUrl from '@/utils/getBackendUrl';

/** Replace personal task links for a knowledge; preserve other executors' links. */
export default async function saveOwnKnowledgeTasks(projectId: number, knowledgeId: number, taskIds: number[]): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}/tasks`, { method: 'PUT', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ task_ids: taskIds }) });
	if (!response.ok) { throw new Error('Не удалось сохранить связи с задачами. Проверьте назначения.') }
}
