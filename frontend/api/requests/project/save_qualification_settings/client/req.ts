import getBackendUrl from '@/utils/getBackendUrl';
import type { ProjectQualificationSettings } from '@/api/types/project-qualification.types';

/** Save the assignment mode and coefficients for an owned project. */
export default async function saveProjectQualificationSettings(
	projectId: number,
	settings: ProjectQualificationSettings
): Promise<void> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/qualification-settings`,
		{
			method: 'PUT',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(settings)
		}
	);
	if (!response.ok) {
		throw new Error('Не удалось сохранить настройки автоподбора');
	}
}
