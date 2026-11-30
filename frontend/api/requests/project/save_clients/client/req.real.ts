import getBackendUrl from '@/utils/getBackendUrl';
import RequestError from '@/api/utils/error';
import parseErrorMessage from '@/utils/parseErrorMessage';
import type { ProjectClient } from '../../create_project/types';

/** Replace clients for an owned project, throwing the API error on failure. */
export default async function saveProjectClientsReal(projectId: number, clients: ProjectClient[]): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/project/${projectId}/clients`, {
		method: 'PUT',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ clients })
	});
	if (!response.ok) {
		throw new RequestError(await parseErrorMessage(response, response.statusText), response.status);
	}
}
