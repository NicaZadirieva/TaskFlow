import getBackendUrl from '@/utils/getBackendUrl';
import type { ProjectOvertimeRule } from '@/api/types/project-overtime-rule.types';

/** Save the project overtime rule or clear it with null to restore specialist tariffs. */
export default async function saveProjectOvertimeRule(
	projectId: number,
	rule: ProjectOvertimeRule | null
): Promise<void> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/overtime-rule`,
		{
			method: 'PUT',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify(rule)
		}
	);
	if (!response.ok) {
		throw new Error('Не удалось сохранить правило коэффициентов');
	}
}
