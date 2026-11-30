import getBackendUrl from '@/utils/getBackendUrl';

/** Access project knowledge; reject the promise when the request fails. */
export default async function resolveQuestion(projectId: number, questionId: number, input: { reason?: string; accepted_answer_id?: number }): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge/questions/${questionId}/resolve`, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) });
	if (!response.ok) {
		throw new Error('Не удалось выполнить действие с базой знаний. Проверьте доступ и введенные данные.');
	}

}
