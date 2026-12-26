import getBackendUrl from '@/utils/getBackendUrl';
import type {
	ProjectOvertimeRule,
	ProjectOvertimeSpecialistRule
} from '@/api/types/project-overtime-rule.types';

function toSpecialistRule(
	rule: ProjectOvertimeSpecialistRule
): ProjectOvertimeSpecialistRule {
	return {
		user_id: Number(rule.user_id),
		threshold_hours: Number(rule.threshold_hours),
		first_hours_coefficient: Number(rule.first_hours_coefficient),
		subsequent_hours_coefficient: Number(rule.subsequent_hours_coefficient),
		application_order: rule.application_order
	};
}

/** Load individual specialist overtime rules; null means no coefficients are set. */
export default async function getProjectOvertimeRule(
	projectId: number
): Promise<ProjectOvertimeRule | null> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/overtime-rule`,
		{ credentials: 'include' }
	);
	if (!response.ok) {
		throw new Error('Не удалось загрузить правило коэффициентов');
	}
	const rule = await response.json();
	if (rule == null) {
		return null;
	}
	return {
		specialists: (rule.specialists ?? []).map(toSpecialistRule)
	};
}
