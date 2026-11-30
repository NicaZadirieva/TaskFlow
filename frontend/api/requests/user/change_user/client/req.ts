'use client';

import isMockEnabled from '@/utils/isMockEnabled';
import getBackendUrl from '@/utils/getBackendUrl';
import parseErrorMessage from '@/utils/parseErrorMessage';
import RequestError from '@/api/utils/error';
import type { User } from '@/entities/user.interface';

export default async function changeUserReq(id: number, user: User) {
	if (isMockEnabled()) {
		return;
	}
	const response = await fetch(`${getBackendUrl()}/user/${id}`, {
		method: 'PUT',
		credentials: 'include',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({
			id: user.id,
			work_schedule: user.work_schedule,
			name: user.name,
			login: user.login,
			email: user.email,
			role: user.role,
			is_active: user.isActive,
			hourly_rate: user.hourlyRate,
			qualifications: user.qualifications
		})
	});
	if (!response.ok) {
		throw new RequestError(
			await parseErrorMessage(response, response.statusText),
			response.status
		);
	}
}
