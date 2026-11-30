import getBackendUrl from '@/utils/getBackendUrl';
import type { KnowledgeQuestion } from '@/api/types/knowledge.types';

/** Access project knowledge; reject the promise when the request fails. */
export default async function createQuestion(projectId: number, knowledgeId: number, input: { text: string; task_id?: number }): Promise<KnowledgeQuestion> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/${knowledgeId}/questions`, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) });
	if (!response.ok) {
		throw new Error('Не удалось выполнить действие с базой знаний. Проверьте доступ и введенные данные.');
	}
	return await response.json();
}
