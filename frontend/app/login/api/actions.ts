'use server';

import { logInReq } from '@/api/requests';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { TenantRole } from '@/api/types/user.types';
import RequestError from '@/api/utils/error';
import { cookies } from 'next/headers';

/** Starts a session and returns the landing page for the authenticated role, or a login error. */
export async function loginAction(email: string, password: string) {
	try {
		const jwt = await logInReq(email, password);

		(await cookies()).set({
			name: 'jwt',
			value: jwt,
			httpOnly: true,
			secure: process.env.NODE_ENV === 'production',
			sameSite: 'lax',
			path: '/',
			maxAge: 60 * 60
		});

		const user = await getCurrentUserServerReq();
		const landingPages: Record<TenantRole, string> = {
			[TenantRole.OWNER]: '/',
			[TenantRole.CLIENT]: '/projects',
			[TenantRole.TEAM]: `/tasks?user=${user.user_id}`
		};
		const redirectTo = landingPages[user.role];

		return { success: true, redirectTo };
	} catch (e) {
		console.error(e);
		if (e instanceof RequestError) {
			return { error: e.message, status: e.statusCode };
		}
		return {
			error: 'Произошла ошибка. Обратитесь к администратору',
			status: 401
		};
	}
}
