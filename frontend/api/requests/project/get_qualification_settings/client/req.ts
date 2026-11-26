import getBackendUrl from '@/utils/getBackendUrl';
import type { ProjectQualificationSettings } from '@/api/types/project-qualification.types';

/** Load the saved assignment mode and coefficients for an owned project. */
export default async function getProjectQualificationSettings(
	projectId: number
): Promise<ProjectQualificationSettings> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/qualification-settings`,
		{ credentials: 'include' }
	);
	if (!response.ok) {
		throw new Error('Не удалось загрузить настройки автоподбора');
	}
	const settings: ProjectQualificationSettings = await response.json();
	return {
		...settings,
		coefficients: settings.coefficients.map((entry) => ({
			...entry,
			coefficient: Number(entry.coefficient)
		}))
	};
}
