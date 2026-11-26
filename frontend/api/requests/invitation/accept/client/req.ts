import getBackendUrl from '@/utils/getBackendUrl';
import isMockEnabled from '@/utils/isMockEnabled';
import acceptInvitationMock from '../req.mock';
import InvitationAcceptanceError from '../error';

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
		referrerPolicy: 'no-referrer',
		redirect: 'error',
		signal: AbortSignal.timeout(30000),
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify(dto)
	});
	if (response.status !== 204) {
		let message = 'Не удалось отправить, попробуйте ещё раз';
		if ([400, 404, 410].includes(response.status)) {
			message =
				'Приглашение недействительно или истекло. Попросите владельца отправить новое.';
		} else if (response.status === 409) {
			message =
				'Аккаунт с этим email уже существует. Войдите и попросите владельца назначить вас на задачу.';
		} else if (response.status === 422) {
			message =
				'Проверьте имя и пароль. Если данные верны, попросите владельца отправить новое приглашение.';
		}
		throw new InvitationAcceptanceError(response.status, message);
	}
}
