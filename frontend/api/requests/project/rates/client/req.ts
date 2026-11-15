import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';

export type ProjectRate = {
	user_id: number;
	role: string;
	hourly_rate: number;
};

export async function getProjectRates(
	projectId: number
): Promise<ProjectRate[]> {
	if (isMockEnabled()) return [];
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/rates`,
		{ credentials: 'include' }
	);
	if (!response.ok) throw new Error('Не удалось загрузить ставки');
	return response.json();
}

export async function saveProjectRates(
	projectId: number,
	rates: ProjectRate[]
): Promise<void> {
	if (isMockEnabled()) return;
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/rates`,
		{
			method: 'PUT',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(rates)
		}
	);
	if (!response.ok) throw new Error('Не удалось сохранить ставки');
}
