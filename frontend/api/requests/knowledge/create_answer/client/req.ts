import getBackendUrl from '@/utils/getBackendUrl';
import type { KnowledgeAnswer, AnswerInput } from '@/api/types/knowledge.types';

/** Access project knowledge; reject the promise when the request fails. */
export default async function createAnswer(projectId: number, questionId: number, input: AnswerInput): Promise<KnowledgeAnswer> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/questions/${questionId}/answers`, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) });
	if (!response.ok) {
		throw new Error('Не удалось выполнить действие с базой знаний. Проверьте доступ и введенные данные.');
	}
	return await response.json();
}
