import getBackendUrl from '@/utils/getBackendUrl';
/** Access the current executor's knowledge selection for a task. */
export default async function saveTaskKnowledge(taskId: number, knowledgeIds: number[]): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/task/${taskId}/knowledge`, { method: 'PUT', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ knowledge_ids: knowledgeIds }) });
	if (!response.ok) { throw new Error('Не удалось сохранить или загрузить недостающие знания задачи') }

}
