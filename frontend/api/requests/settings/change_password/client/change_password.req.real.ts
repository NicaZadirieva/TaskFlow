import { User } from '@/entities/user.interface';
import getBackendUrl from '@/utils/getBackendUrl';
import RequestError from '@/api/utils/error';
import parseErrorMessage from '@/utils/parseErrorMessage';

/** Changes a user's password, or throws the backend error on failure. */
export default async function changePasswordReqReal(
	user: User,
	new_password: string
): Promise<void> {
	const response = await fetch(`${getBackendUrl()}/user/${user.id}/password`, {
		method: 'PATCH',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ new_password })
	});
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
}
