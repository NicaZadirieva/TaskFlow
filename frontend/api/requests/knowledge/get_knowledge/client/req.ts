import getBackendUrl from '@/utils/getBackendUrl';
import type { Knowledge } from '@/api/types/knowledge.types';

/** Access project knowledge; reject the promise when the request fails. */
export default async function getKnowledge(projectId: number): Promise<Knowledge[]> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/knowledge`, { credentials: 'include' });
	if (!response.ok) {
		throw new Error('Не удалось выполнить действие с базой знаний. Проверьте доступ и введенные данные.');
	}
	return await response.json();
}
