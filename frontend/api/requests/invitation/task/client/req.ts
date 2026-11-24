import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import inviteMock from '../req.mock';

export interface InviteTaskRequest {
	task_id: number;
	email: string;
	role_in_task: string;
	planned: number;
}

/** Assign an existing member or send a registration invitation; reject API failures. */
export default async function inviteToTask(
	dto: InviteTaskRequest
): Promise<{ status: string }> {
	if (isMockEnabled()) {
		return inviteMock();
	}
	const response = await fetch(`${getBackendUrl()}/invitation/task`, {
		method: 'POST',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(dto)
	});
	if (!response.ok) {
		throw new Error(
			'Не удалось пригласить: проверьте email, доступность участника и настройки почты.'
		);
	}
	return response.json();
}
