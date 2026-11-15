import getBackendUrl from '@/utils/getBackendUrl';
import RequestError from '@/api/utils/error';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { UpdateProjectBudgetRequest } from '../types';

/** Saves the project's budget and hours, or throws the API error on failure. */
export async function updateProjectBudgetReal(
	projectId: number,
	values: UpdateProjectBudgetRequest
): Promise<void> {
	const response = await fetch(
		`${getBackendUrl()}/project/${projectId}/budget`,
		{
			method: 'PATCH',
			credentials: 'include',
			headers: { 'Content-Type': 'application/json' },
			body: JSON.stringify({
				budget: values.budget ?? null,
				budget_hours: values.budget_hours ?? null
			})
		}
	);
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
}
