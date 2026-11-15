import getBackendUrl from '@/utils/getBackendUrl';
import type { ProjectRate } from '@/api/types/project-rate.types';

/** Replaces the project's rate list, throwing if the API rejects the request. */
export async function saveProjectRates(
	projectId: number,
	rates: ProjectRate[]
): Promise<void> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/rates`,
		{
			method: 'PUT',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(rates)
		}
	);
	if (response.status === 409) {
		throw new Error(
			'Нельзя менять ставки активных исполнителей в начавшемся проекте'
		);
	}
	if (!response.ok) {
		throw new Error('Не удалось сохранить ставки');
	}
}
