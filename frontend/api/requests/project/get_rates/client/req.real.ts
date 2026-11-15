import getBackendUrl from '@/utils/getBackendUrl';
import type { ProjectRate } from '@/api/types/project-rate.types';

/** Loads project rates, throwing if the current user cannot access them. */
export async function getProjectRates(
	projectId: number
): Promise<ProjectRate[]> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/rates`,
		{ credentials: 'include' }
	);
	if (!response.ok) {
		throw new Error('Не удалось загрузить ставки');
	}
	return response.json();
}
