import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import acceptInvitationMock from '../req.mock';

export interface AcceptInvitationRequest {
	token: string;
	name: string;
	password: string;
}

/** Register the recipient of a single-use link; reject expired or reused links. */
export default async function acceptInvitation(
	dto: AcceptInvitationRequest
): Promise<void> {
	if (isMockEnabled()) {
		await acceptInvitationMock();
		return;
	}
	const response = await fetch(`${getBackendUrl()}/invitation/accept`, {
		method: 'POST',
		credentials: 'omit',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(dto)
	});
	if (!response.ok) {
		throw new Error(
			'Не удалось зарегистрироваться. Ссылка могла истечь или быть использована. Запросите новое приглашение у владельца.'
		);
	}
}
