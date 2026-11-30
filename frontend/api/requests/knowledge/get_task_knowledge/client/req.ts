import getBackendUrl from '@/utils/getBackendUrl';
/** Access the current executor's knowledge selection for a task. */
export default async function getTaskKnowledge(taskId: number): Promise<{ knowledge_ids: number[] }> {
	const response = await fetch(`${getBackendUrl()}/task/${taskId}/knowledge`, { credentials: 'include' });
	if (!response.ok) { throw new Error('Не удалось сохранить или загрузить недостающие знания задачи') }
	return await response.json();
}
