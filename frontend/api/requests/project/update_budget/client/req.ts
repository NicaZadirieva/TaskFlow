import isMockEnabled from '@/utils/isMockEnabled';
import { updateProjectBudgetMock } from '../req.mock';
import type { UpdateProjectBudgetRequest } from '../types';
import { updateProjectBudgetReal } from './req.real';

/** Saves project limits using the configured API or demo request. */
export default async function updateProjectBudget(
	projectId: number,
	values: UpdateProjectBudgetRequest
): Promise<void> {
	if (isMockEnabled()) {
		return updateProjectBudgetMock();
	}
	return updateProjectBudgetReal(projectId, values);
}
