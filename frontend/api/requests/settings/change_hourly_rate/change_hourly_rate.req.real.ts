'use client';

import changeUserReq from '@/api/requests/user/change_user/client/req';
import type { User } from '@/entities/user.interface';

/** Saves the user's default rate and returns success or the request error detail. */
export default async function changeHourlyRateReqReal(
	user: User,
	hourly_rate: number
): Promise<{ success: boolean; detail?: string }> {
	try {
		await changeUserReq(user.id, { ...user, hourlyRate: hourly_rate });
		return { success: true };
	} catch (error) {
		return {
			success: false,
			detail:
				error instanceof Error ? error.message : 'Не удалось сохранить ставку'
		};
	}
}
